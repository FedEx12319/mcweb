from fastapi import FastAPI, APIRouter, HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional
import uuid
from datetime import datetime, timezone, timedelta
import bcrypt
import jwt
from enum import Enum

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# JWT configuration
SECRET_KEY = "minecraft-secret-key-2024"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

security = HTTPBearer()

class UserRole(str, Enum):
    USER = "user"
    ADMIN = "admin"

class ForumCategory(str, Enum):
    GENERAL = "general_discussion"
    UPDATES = "updates"
    ANNOUNCEMENTS = "announcements"

class SupportStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"

# Models
class User(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    username: str
    password_hash: str
    role: UserRole = UserRole.USER
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class UserCreate(BaseModel):
    username: str
    password: str

class UserLogin(BaseModel):
    username: str
    password: str

class UserResponse(BaseModel):
    id: str
    username: str
    role: UserRole
    created_at: datetime

class ForumPost(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    content: str
    author_id: str
    author_username: str
    category: ForumCategory
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    replies_count: int = 0

class ForumPostCreate(BaseModel):
    title: str
    content: str
    category: ForumCategory

class ForumReply(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    post_id: str
    content: str
    author_id: str
    author_username: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class ForumReplyCreate(BaseModel):
    content: str

class SupportRequest(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    content: str
    author_id: str
    author_username: str
    status: SupportStatus = SupportStatus.PENDING
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    admin_response: Optional[str] = None

class SupportRequestCreate(BaseModel):
    title: str
    content: str

class SupportRequestUpdate(BaseModel):
    status: SupportStatus
    admin_response: Optional[str] = None

class Token(BaseModel):
    access_token: str
    token_type: str
    user: UserResponse

class ServerInfo(BaseModel):
    ip: str = "play.examplemcserver.com"
    rules: List[str] = [
        "Tüm oyunculara saygılı olun",
        "Hile veya hack kullanmayın", 
        "Eğlenin ve oyunun tadını çıkarın!",
        "Sorunları yöneticilere bildirin"
    ]

# Utility functions
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Kimlik bilgileri doğrulanamadı",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
    except jwt.PyJWTError:
        raise credentials_exception
    
    user = await db.users.find_one({"username": username})
    if user is None:
        raise credentials_exception
    return User(**user)

async def get_admin_user(current_user: User = Depends(get_current_user)):
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Yetersiz yetki"
        )
    return current_user

# Create admin user on startup
async def create_admin_user():
    existing_admin = await db.users.find_one({"username": "admin"})
    if not existing_admin:
        admin_user = User(
            username="admin",
            password_hash=hash_password("Minecraft123"),
            role=UserRole.ADMIN
        )
        await db.users.insert_one(admin_user.dict())
        print("Admin kullanıcısı başarıyla oluşturuldu!")

# Routes
@api_router.get("/")
async def root():
    return {"message": "Minecraft Takım Websitesi API"}

@api_router.get("/server-info", response_model=ServerInfo)
async def get_server_info():
    return ServerInfo()

# Authentication routes
@api_router.post("/auth/register", response_model=UserResponse)
async def register(user_data: UserCreate):
    # Check if user exists
    existing_user = await db.users.find_one({"username": user_data.username})
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bu kullanıcı adı zaten kayıtlı"
        )
    
    # Create new user
    user = User(
        username=user_data.username,
        password_hash=hash_password(user_data.password)
    )
    await db.users.insert_one(user.dict())
    return UserResponse(**user.dict())

@api_router.post("/auth/login", response_model=Token)
async def login(user_data: UserLogin):
    user = await db.users.find_one({"username": user_data.username})
    if not user or not verify_password(user_data.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Yanlış kullanıcı adı veya şifre"
        )
    
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user["username"]}, expires_delta=access_token_expires
    )
    
    return Token(
        access_token=access_token,
        token_type="bearer",
        user=UserResponse(**user)
    )

@api_router.get("/auth/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    return UserResponse(**current_user.dict())

# Forum routes
@api_router.post("/forum/posts", response_model=ForumPost)
async def create_forum_post(post_data: ForumPostCreate, current_user: User = Depends(get_current_user)):
    post = ForumPost(
        title=post_data.title,
        content=post_data.content,
        author_id=current_user.id,
        author_username=current_user.username,
        category=post_data.category
    )
    await db.forum_posts.insert_one(post.dict())
    return post

@api_router.get("/forum/posts", response_model=List[ForumPost])
async def get_forum_posts(category: Optional[ForumCategory] = None):
    query = {}
    if category:
        query["category"] = category
    
    posts = await db.forum_posts.find(query).sort("created_at", -1).to_list(100)
    return [ForumPost(**post) for post in posts]

@api_router.get("/forum/posts/{post_id}", response_model=ForumPost)
async def get_forum_post(post_id: str):
    post = await db.forum_posts.find_one({"id": post_id})
    if not post:
        raise HTTPException(status_code=404, detail="Gönderi bulunamadı")
    return ForumPost(**post)

@api_router.post("/forum/posts/{post_id}/replies", response_model=ForumReply)
async def create_forum_reply(post_id: str, reply_data: ForumReplyCreate, current_user: User = Depends(get_current_user)):
    # Check if post exists
    post = await db.forum_posts.find_one({"id": post_id})
    if not post:
        raise HTTPException(status_code=404, detail="Gönderi bulunamadı")
    
    reply = ForumReply(
        post_id=post_id,
        content=reply_data.content,
        author_id=current_user.id,
        author_username=current_user.username
    )
    await db.forum_replies.insert_one(reply.dict())
    
    # Update reply count
    await db.forum_posts.update_one(
        {"id": post_id}, 
        {"$inc": {"replies_count": 1}}
    )
    
    return reply

@api_router.get("/forum/posts/{post_id}/replies", response_model=List[ForumReply])
async def get_forum_replies(post_id: str):
    replies = await db.forum_replies.find({"post_id": post_id}).sort("created_at", 1).to_list(100)
    return [ForumReply(**reply) for reply in replies]

# Support routes
@api_router.post("/support/requests", response_model=SupportRequest)
async def create_support_request(request_data: SupportRequestCreate, current_user: User = Depends(get_current_user)):
    support_request = SupportRequest(
        title=request_data.title,
        content=request_data.content,
        author_id=current_user.id,
        author_username=current_user.username
    )
    await db.support_requests.insert_one(support_request.dict())
    return support_request

@api_router.get("/support/requests", response_model=List[SupportRequest])
async def get_support_requests(show_all: bool = False, current_user: User = Depends(get_current_user)):
    if current_user.role == UserRole.ADMIN and show_all:
        # Admin can see all requests
        requests = await db.support_requests.find().sort("created_at", -1).to_list(100)
    else:
        # Regular users see only approved requests
        requests = await db.support_requests.find({"status": SupportStatus.APPROVED}).sort("created_at", -1).to_list(100)
    
    return [SupportRequest(**req) for req in requests]

@api_router.put("/support/requests/{request_id}", response_model=SupportRequest)
async def update_support_request(request_id: str, update_data: SupportRequestUpdate, admin_user: User = Depends(get_admin_user)):
    result = await db.support_requests.update_one(
        {"id": request_id},
        {"$set": update_data.dict(exclude_unset=True)}
    )
    
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Destek talebi bulunamadı")
    
    updated_request = await db.support_requests.find_one({"id": request_id})
    return SupportRequest(**updated_request)

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("startup")
async def startup_event():
    await create_admin_user()

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()