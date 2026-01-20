from fastapi import FastAPI, APIRouter, HTTPException, Depends, Header, UploadFile, File
from fastapi.responses import JSONResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from contextlib import asynccontextmanager
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional
import uuid
from datetime import datetime, timezone, timedelta
import httpx
import bcrypt
import jwt
import base64

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

@asynccontextmanager
async def lifespan(app: FastAPI):
    # This code runs when the server starts
    try:
        # Send a ping to confirm a successful connection
        await db.command('ping')
        print("✅ Successfully connected to MongoDB UNidb!")
    except Exception as e:
        print(f"❌ Could not connect to MongoDB: {e}")
    yield
    # Code here runs when the server stops

# Update your FastAPI initialization to use this lifespan
app = FastAPI(title="UNISCOPE Student Portal API", lifespan=lifespan)

# JWT Configuration
JWT_SECRET = os.environ.get('JWT_SECRET', 'uniscope-secret-key-2024')
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_HOURS = 168  # 7 days

# Create the main app
app = FastAPI(title="UNISCOPE Student Portal API")

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ===================== Pydantic Models =====================

# Auth Models
class UserCreate(BaseModel):
    full_name: str
    email: EmailStr
    password: str

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class User(BaseModel):
    user_id: str
    full_name: str
    email: str
    picture: Optional[str] = None
    auth_provider: str = "local"  # "local" or "google"
    created_at: datetime

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: User

class SessionDataResponse(BaseModel):
    id: str
    email: str
    name: str
    picture: Optional[str] = None
    session_token: str

# Library Models
class Faculty(BaseModel):
    faculty_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    description: Optional[str] = None

class Department(BaseModel):
    department_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    faculty_id: str
    name: str
    description: Optional[str] = None

class Book(BaseModel):
    book_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    author: str
    description: Optional[str] = None
    department_id: str
    is_free: bool = True
    price: float = 0.0
    cover_image: Optional[str] = None  # base64
    document_url: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

# AI Learning Models
class Course(BaseModel):
    course_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    description: str
    department_id: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class PassQuestion(BaseModel):
    question_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    course_id: str
    year: int
    title: str
    questions: List[str]
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class AIChat(BaseModel):
    message: str
    context: Optional[str] = None

class AIChatResponse(BaseModel):
    response: str
    timestamp: datetime

# Campus Reporting Models
class CampusReport(BaseModel):
    report_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    title: str
    description: str
    category: str  # maintenance, safety, suggestion
    location_lat: Optional[float] = None
    location_lng: Optional[float] = None
    location_name: Optional[str] = None
    images: List[str] = []  # base64 images
    status: str = "pending"  # pending, in_progress, resolved
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class CampusReportCreate(BaseModel):
    title: str
    description: str
    category: str
    location_lat: Optional[float] = None
    location_lng: Optional[float] = None
    location_name: Optional[str] = None
    images: List[str] = []

# Cloud Storage Models (Mock)
class CloudFile(BaseModel):
    file_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    filename: str
    file_type: str
    file_size: int
    file_data: str  # base64
    folder: str = "My Files"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

# Payment Models (Mock)
class PaymentRequest(BaseModel):
    book_id: str
    phone_number: str
    amount: float

class PaymentResponse(BaseModel):
    transaction_id: str
    status: str
    message: str

# ===================== Helper Functions =====================

def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode(), hashed.encode())

def create_jwt_token(user_id: str) -> str:
    payload = {
        "user_id": user_id,
        "exp": datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRATION_HOURS),
        "iat": datetime.now(timezone.utc)
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

def decode_jwt_token(token: str) -> Optional[dict]:
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None

async def get_current_user(authorization: Optional[str] = Header(None)) -> Optional[User]:
    if not authorization:
        return None
    
    try:
        token = authorization.replace("Bearer ", "")
        payload = decode_jwt_token(token)
        if not payload:
            return None
        
        user_doc = await db.users.find_one({"user_id": payload["user_id"]}, {"_id": 0})
        if user_doc:
            return User(**user_doc)
    except Exception as e:
        logger.error(f"Auth error: {e}")
    return None

async def require_auth(authorization: Optional[str] = Header(None)) -> User:
    user = await get_current_user(authorization)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")
    return user

# ===================== Auth Endpoints =====================

@api_router.post("/auth/register", response_model=TokenResponse)
async def register(user_data: UserCreate):
    # Check if user exists
    existing = await db.users.find_one({"email": user_data.email}, {"_id": 0})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    user_id = f"user_{uuid.uuid4().hex[:12]}"
    user_doc = {
        "user_id": user_id,
        "full_name": user_data.full_name,
        "email": user_data.email,
        "password_hash": hash_password(user_data.password),
        "picture": None,
        "auth_provider": "local",
        "created_at": datetime.now(timezone.utc)
    }
    
    await db.users.insert_one(user_doc)
    
    token = create_jwt_token(user_id)
    user = User(
        user_id=user_id,
        full_name=user_data.full_name,
        email=user_data.email,
        picture=None,
        auth_provider="local",
        created_at=user_doc["created_at"]
    )
    
    return TokenResponse(access_token=token, user=user)

@api_router.post("/auth/login", response_model=TokenResponse)
async def login(login_data: UserLogin):
    user_doc = await db.users.find_one({"email": login_data.email}, {"_id": 0})
    if not user_doc:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    if user_doc.get("auth_provider") == "google":
        raise HTTPException(status_code=400, detail="Please use Google Sign-In")
    
    if not verify_password(login_data.password, user_doc.get("password_hash", "")):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    token = create_jwt_token(user_doc["user_id"])
    user = User(
        user_id=user_doc["user_id"],
        full_name=user_doc["full_name"],
        email=user_doc["email"],
        picture=user_doc.get("picture"),
        auth_provider=user_doc.get("auth_provider", "local"),
        created_at=user_doc["created_at"]
    )
    
    return TokenResponse(access_token=token, user=user)

@api_router.post("/auth/google/callback", response_model=TokenResponse)
async def google_callback(session_id: str):
    """Exchange session_id from Emergent Auth for user data and create/login user"""
    try:
        async with httpx.AsyncClient() as client_http:
            response = await client_http.get(
                "https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data",
                headers={"X-Session-ID": session_id}
            )
            
            if response.status_code != 200:
                raise HTTPException(status_code=401, detail="Invalid session")
            
            google_data = response.json()
            
            # Check if user exists
            existing = await db.users.find_one({"email": google_data["email"]}, {"_id": 0})
            
            if existing:
                # Login existing user
                user_id = existing["user_id"]
                user = User(
                    user_id=user_id,
                    full_name=existing["full_name"],
                    email=existing["email"],
                    picture=existing.get("picture") or google_data.get("picture"),
                    auth_provider="google",
                    created_at=existing["created_at"]
                )
            else:
                # Create new user
                user_id = f"user_{uuid.uuid4().hex[:12]}"
                user_doc = {
                    "user_id": user_id,
                    "full_name": google_data["name"],
                    "email": google_data["email"],
                    "picture": google_data.get("picture"),
                    "auth_provider": "google",
                    "created_at": datetime.now(timezone.utc)
                }
                await db.users.insert_one(user_doc)
                
                user = User(
                    user_id=user_id,
                    full_name=google_data["name"],
                    email=google_data["email"],
                    picture=google_data.get("picture"),
                    auth_provider="google",
                    created_at=user_doc["created_at"]
                )
            
            token = create_jwt_token(user_id)
            return TokenResponse(access_token=token, user=user)
            
    except httpx.HTTPError as e:
        logger.error(f"Google auth error: {e}")
        raise HTTPException(status_code=500, detail="Authentication failed")

@api_router.get("/auth/me", response_model=User)
async def get_me(current_user: User = Depends(require_auth)):
    return current_user

# ===================== Library Endpoints =====================

@api_router.get("/faculties", response_model=List[Faculty])
async def get_faculties():
    faculties = await db.faculties.find({}, {"_id": 0}).to_list(100)
    return [Faculty(**f) for f in faculties]

@api_router.get("/departments/{faculty_id}", response_model=List[Department])
async def get_departments(faculty_id: str):
    departments = await db.departments.find({"faculty_id": faculty_id}, {"_id": 0}).to_list(100)
    return [Department(**d) for d in departments]

@api_router.get("/books/{department_id}", response_model=List[Book])
async def get_books(department_id: str):
    books = await db.books.find({"department_id": department_id}, {"_id": 0}).to_list(100)
    return [Book(**b) for b in books]

@api_router.get("/books", response_model=List[Book])
async def get_all_books():
    books = await db.books.find({}, {"_id": 0}).to_list(100)
    return [Book(**b) for b in books]

# ===================== AI Learning Endpoints =====================

@api_router.get("/courses/{department_id}", response_model=List[Course])
async def get_courses(department_id: str):
    courses = await db.courses.find({"department_id": department_id}, {"_id": 0}).to_list(100)
    return [Course(**c) for c in courses]

@api_router.get("/pass-questions/{course_id}", response_model=List[PassQuestion])
async def get_pass_questions(course_id: str):
    questions = await db.pass_questions.find({"course_id": course_id}, {"_id": 0}).to_list(100)
    return [PassQuestion(**q) for q in questions]

@api_router.post("/ai/chat", response_model=AIChatResponse)
async def ai_chat(chat: AIChat, current_user: User = Depends(require_auth)):
    """AI-powered chat using Gemini via Emergent LLM Key"""
    try:
        from emergentintegrations.llm.chat import LlmChat, UserMessage
        
        api_key = os.environ.get('EMERGENT_LLM_KEY')
        if not api_key:
            raise HTTPException(status_code=500, detail="AI service not configured")
        
        system_message = """You are UNISCOPE AI, an intelligent academic assistant for university students. 
        You help with:
        - Explaining course concepts and topics
        - Providing study tips and learning strategies
        - Answering questions about academic subjects
        - Helping with past exam questions
        - Offering guidance on academic writing
        Be helpful, accurate, and encouraging. Keep responses concise but informative."""
        
        if chat.context:
            system_message += f"\n\nContext: {chat.context}"
        
        llm_chat = LlmChat(
            api_key=api_key,
            session_id=f"uniscope_{current_user.user_id}",
            system_message=system_message
        ).with_model("gemini", "gemini-2.5-flash")
        
        user_message = UserMessage(text=chat.message)
        response = await llm_chat.send_message(user_message)
        
        # Store chat history
        await db.chat_history.insert_one({
            "user_id": current_user.user_id,
            "message": chat.message,
            "response": response,
            "timestamp": datetime.now(timezone.utc)
        })
        
        return AIChatResponse(
            response=response,
            timestamp=datetime.now(timezone.utc)
        )
        
    except Exception as e:
        logger.error(f"AI chat error: {e}")
        raise HTTPException(status_code=500, detail=f"AI service error: {str(e)}")

# ===================== Campus Reporting Endpoints =====================

@api_router.post("/reports", response_model=CampusReport)
async def create_report(report: CampusReportCreate, current_user: User = Depends(require_auth)):
    report_doc = {
        "report_id": str(uuid.uuid4()),
        "user_id": current_user.user_id,
        "title": report.title,
        "description": report.description,
        "category": report.category,
        "location_lat": report.location_lat,
        "location_lng": report.location_lng,
        "location_name": report.location_name,
        "images": report.images,
        "status": "pending",
        "created_at": datetime.now(timezone.utc)
    }
    
    await db.reports.insert_one(report_doc)
    return CampusReport(**report_doc)

@api_router.get("/reports", response_model=List[CampusReport])
async def get_my_reports(current_user: User = Depends(require_auth)):
    reports = await db.reports.find({"user_id": current_user.user_id}, {"_id": 0}).to_list(100)
    return [CampusReport(**r) for r in reports]

@api_router.get("/reports/all", response_model=List[CampusReport])
async def get_all_reports():
    reports = await db.reports.find({}, {"_id": 0}).to_list(100)
    return [CampusReport(**r) for r in reports]

# ===================== Cloud Storage Endpoints (Mock) =====================

@api_router.post("/cloud/upload", response_model=CloudFile)
async def upload_to_cloud(
    filename: str,
    file_type: str,
    file_data: str,
    folder: str = "My Files",
    current_user: User = Depends(require_auth)
):
    """Mock Google Drive upload - stores file in MongoDB"""
    file_doc = {
        "file_id": str(uuid.uuid4()),
        "user_id": current_user.user_id,
        "filename": filename,
        "file_type": file_type,
        "file_size": len(file_data),
        "file_data": file_data,
        "folder": folder,
        "created_at": datetime.now(timezone.utc)
    }
    
    await db.cloud_files.insert_one(file_doc)
    return CloudFile(**file_doc)

@api_router.get("/cloud/files", response_model=List[CloudFile])
async def get_cloud_files(current_user: User = Depends(require_auth)):
    files = await db.cloud_files.find({"user_id": current_user.user_id}, {"_id": 0}).to_list(100)
    # Don't return file_data in list view for performance
    return [CloudFile(**{**f, "file_data": ""}) for f in files]

@api_router.get("/cloud/files/{file_id}", response_model=CloudFile)
async def get_cloud_file(file_id: str, current_user: User = Depends(require_auth)):
    file_doc = await db.cloud_files.find_one(
        {"file_id": file_id, "user_id": current_user.user_id}, 
        {"_id": 0}
    )
    if not file_doc:
        raise HTTPException(status_code=404, detail="File not found")
    return CloudFile(**file_doc)

@api_router.delete("/cloud/files/{file_id}")
async def delete_cloud_file(file_id: str, current_user: User = Depends(require_auth)):
    result = await db.cloud_files.delete_one(
        {"file_id": file_id, "user_id": current_user.user_id}
    )
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="File not found")
    return {"message": "File deleted successfully"}

# ===================== Payment Endpoints (Mock MTN MoMo) =====================

@api_router.post("/payment/mtn-momo", response_model=PaymentResponse)
async def process_mtn_payment(payment: PaymentRequest, current_user: User = Depends(require_auth)):
    """Mock MTN Mobile Money payment processing"""
    # Verify book exists and get price
    book = await db.books.find_one({"book_id": payment.book_id}, {"_id": 0})
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    
    if book.get("is_free", True):
        raise HTTPException(status_code=400, detail="This book is free")
    
    # Mock payment processing
    transaction_id = f"MTN_{uuid.uuid4().hex[:12].upper()}"
    
    # Store payment record
    payment_doc = {
        "transaction_id": transaction_id,
        "user_id": current_user.user_id,
        "book_id": payment.book_id,
        "phone_number": payment.phone_number,
        "amount": payment.amount,
        "status": "success",
        "payment_method": "mtn_momo",
        "created_at": datetime.now(timezone.utc)
    }
    
    await db.payments.insert_one(payment_doc)
    
    # Grant access to the book
    await db.user_books.insert_one({
        "user_id": current_user.user_id,
        "book_id": payment.book_id,
        "purchased_at": datetime.now(timezone.utc)
    })
    
    return PaymentResponse(
        transaction_id=transaction_id,
        status="success",
        message="Payment successful! You now have access to this book."
    )

@api_router.get("/payment/my-books")
async def get_purchased_books(current_user: User = Depends(require_auth)):
    """Get list of books user has purchased"""
    purchases = await db.user_books.find({"user_id": current_user.user_id}, {"_id": 0}).to_list(100)
    book_ids = [p["book_id"] for p in purchases]
    return {"purchased_book_ids": book_ids}

# ===================== Seed Data Endpoint =====================

@api_router.post("/seed")
async def seed_database():
    """Seed database with sample data"""
    # Check if already seeded
    existing = await db.faculties.find_one()
    if existing:
        return {"message": "Database already seeded"}
    
    # Faculties
    faculties = [
        {"faculty_id": "fac_science", "name": "Faculty of Science", "description": "Natural and Applied Sciences"},
        {"faculty_id": "fac_arts", "name": "Faculty of Arts", "description": "Humanities and Social Sciences"},
        {"faculty_id": "fac_engineering", "name": "Faculty of Engineering", "description": "Engineering and Technology"},
        {"faculty_id": "fac_business", "name": "Faculty of Business", "description": "Business and Management Studies"},
    ]
    await db.faculties.insert_many(faculties)
    
    # Departments
    departments = [
        {"department_id": "dept_cs", "faculty_id": "fac_science", "name": "Computer Science", "description": "Programming and Computing"},
        {"department_id": "dept_math", "faculty_id": "fac_science", "name": "Mathematics", "description": "Pure and Applied Mathematics"},
        {"department_id": "dept_physics", "faculty_id": "fac_science", "name": "Physics", "description": "Classical and Modern Physics"},
        {"department_id": "dept_english", "faculty_id": "fac_arts", "name": "English", "description": "English Language and Literature"},
        {"department_id": "dept_history", "faculty_id": "fac_arts", "name": "History", "description": "World and African History"},
        {"department_id": "dept_civil", "faculty_id": "fac_engineering", "name": "Civil Engineering", "description": "Structural and Construction"},
        {"department_id": "dept_electrical", "faculty_id": "fac_engineering", "name": "Electrical Engineering", "description": "Power and Electronics"},
        {"department_id": "dept_accounting", "faculty_id": "fac_business", "name": "Accounting", "description": "Financial Accounting"},
        {"department_id": "dept_marketing", "faculty_id": "fac_business", "name": "Marketing", "description": "Marketing Management"},
    ]
    await db.departments.insert_many(departments)
    
    # Books
    books = [
        {"book_id": "book_1", "title": "Introduction to Programming", "author": "John Smith", "description": "Learn Python basics", "department_id": "dept_cs", "is_free": True, "price": 0},
        {"book_id": "book_2", "title": "Data Structures", "author": "Jane Doe", "description": "Essential data structures", "department_id": "dept_cs", "is_free": False, "price": 5000},
        {"book_id": "book_3", "title": "Calculus I", "author": "Prof. Adams", "description": "Introduction to Calculus", "department_id": "dept_math", "is_free": True, "price": 0},
        {"book_id": "book_4", "title": "Linear Algebra", "author": "Dr. Brown", "description": "Vectors and Matrices", "department_id": "dept_math", "is_free": False, "price": 3500},
        {"book_id": "book_5", "title": "Classical Mechanics", "author": "Prof. Newton", "description": "Newtonian Physics", "department_id": "dept_physics", "is_free": True, "price": 0},
        {"book_id": "book_6", "title": "English Grammar", "author": "Ms. Johnson", "description": "Complete Grammar Guide", "department_id": "dept_english", "is_free": True, "price": 0},
        {"book_id": "book_7", "title": "Financial Accounting", "author": "CPA Williams", "description": "Accounting Fundamentals", "department_id": "dept_accounting", "is_free": False, "price": 4500},
    ]
    await db.books.insert_many(books)
    
    # Courses
    courses = [
        {"course_id": "course_cs101", "title": "CS 101 - Introduction to Programming", "description": "Basic programming concepts", "department_id": "dept_cs"},
        {"course_id": "course_cs201", "title": "CS 201 - Data Structures", "description": "Advanced data structures", "department_id": "dept_cs"},
        {"course_id": "course_math101", "title": "MATH 101 - Calculus", "description": "Differential calculus", "department_id": "dept_math"},
    ]
    await db.courses.insert_many(courses)
    
    # Pass Questions
    pass_questions = [
        {
            "question_id": "pq_1",
            "course_id": "course_cs101",
            "year": 2023,
            "title": "CS 101 Final Exam 2023",
            "questions": [
                "Explain the difference between a list and a tuple in Python.",
                "Write a function to reverse a string.",
                "What is object-oriented programming?"
            ]
        },
        {
            "question_id": "pq_2",
            "course_id": "course_math101",
            "year": 2023,
            "title": "MATH 101 Midterm 2023",
            "questions": [
                "Find the derivative of f(x) = 3x² + 2x - 5",
                "Evaluate the limit as x approaches 0 of sin(x)/x",
                "Find the integral of 2x + 3"
            ]
        },
    ]
    await db.pass_questions.insert_many(pass_questions)
    
    return {"message": "Database seeded successfully"}

# ===================== Health Check =====================

@api_router.get("/")
async def root():
    return {"message": "UNISCOPE API is running", "version": "1.0.0"}

@api_router.get("/health")
async def health_check():
    try:
        await db.command('ping')
        db_status = "connected"
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        db_status = "disconnected"
    return {
        "status": "healthy" if db_status == "connected" else "degraded", 
        "database": db_status,
        "database_name": os.environ.get('DB_NAME'),
        "timestamp": datetime.now(timezone.utc).isoformat()
    }
# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()




