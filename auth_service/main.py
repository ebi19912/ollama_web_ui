import os
from datetime import datetime, timedelta
from typing import Optional, List

from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel, ConfigDict
from sqlalchemy import create_engine, Column, Integer, String, DateTime
from sqlalchemy.orm import declarative_base, sessionmaker, Session

# -- Configuration --
SECRET_KEY = os.environ.get("SECRET_KEY", "supersecretkey-please-change-in-production")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7  # 1 week

os.makedirs("data", exist_ok=True)
SQLALCHEMY_DATABASE_URL = "sqlite:///./data/auth.db"

# -- Database Setup --
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class UserDB(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    role = Column(String, default="user")  # 'admin' or 'user'
    created_at = Column(DateTime, default=datetime.utcnow)

Base.metadata.create_all(bind=engine)

# -- Security Setup --
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

# -- Pydantic Models --
class UserCreate(BaseModel):
    username: str
    password: str

class UserRoleUpdate(BaseModel):
    role: str

class UserOut(BaseModel):
    id: int
    username: str
    role: str
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

class Token(BaseModel):
    access_token: str
    token_type: str
    role: str
    username: str

class TokenData(BaseModel):
    username: Optional[str] = None
    role: Optional[str] = None

# -- Helper Functions --
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)

def get_user_by_username(db: Session, username: str):
    return db.query(UserDB).filter(UserDB.username == username).first()

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

# -- Dependencies --
async def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> UserDB:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        role: str = payload.get("role")
        if username is None:
            raise credentials_exception
        token_data = TokenData(username=username, role=role)
    except JWTError:
        raise credentials_exception

    user = get_user_by_username(db, username=token_data.username)
    if user is None:
        raise credentials_exception
    return user

async def get_current_active_user(current_user: UserDB = Depends(get_current_user)) -> UserDB:
    return current_user

async def get_current_admin_user(current_user: UserDB = Depends(get_current_user)) -> UserDB:
    if current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin privileges required")
    return current_user

# -- FastAPI App --
app = FastAPI(title="Auth Service", version="2.0.0")

@app.get("/health")
def health_check():
    return {"status": "ok", "service": "auth_service"}

@app.post("/register", response_model=UserOut)
def register_user(user: UserCreate, db: Session = Depends(get_db)):
    clean_username = user.username.strip()
    if not clean_username or not user.password.strip():
        raise HTTPException(status_code=400, detail="Username and password cannot be empty")

    if len(clean_username) < 3:
        raise HTTPException(status_code=400, detail="Username must be at least 3 characters")

    db_user = get_user_by_username(db, username=clean_username)
    if db_user:
        raise HTTPException(status_code=400, detail="Username already registered")

    # First user registered in the system is automatically made an admin
    is_first_user = db.query(UserDB).count() == 0
    role = "admin" if is_first_user else "user"

    hashed_password = get_password_hash(user.password)
    new_user = UserDB(username=clean_username, hashed_password=hashed_password, role=role)
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user

@app.post("/token", response_model=Token)
async def login_for_access_token(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    clean_username = form_data.username.strip()
    user = get_user_by_username(db, username=clean_username)
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.username, "role": user.role}, expires_delta=access_token_expires
    )
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "role": user.role,
        "username": user.username
    }

@app.get("/users/me", response_model=UserOut)
async def read_users_me(current_user: UserDB = Depends(get_current_active_user)):
    return current_user

@app.get("/verify_token")
async def verify_token(current_user: UserDB = Depends(get_current_active_user)):
    return {"username": current_user.username, "role": current_user.role, "id": current_user.id}

@app.get("/verify_admin")
async def verify_admin(current_admin: UserDB = Depends(get_current_admin_user)):
    return {"username": current_admin.username, "role": current_admin.role, "id": current_admin.id}

# Admin User Management Endpoints
@app.get("/users", response_model=List[UserOut])
def list_users(current_admin: UserDB = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    return db.query(UserDB).order_by(UserDB.id).all()

@app.put("/users/{username}/role", response_model=UserOut)
def update_user_role(username: str, role_update: UserRoleUpdate, current_admin: UserDB = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    if role_update.role not in ["admin", "user"]:
        raise HTTPException(status_code=400, detail="Invalid role. Must be 'admin' or 'user'")
    
    target_user = get_user_by_username(db, username)
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found")
        
    if target_user.id == current_admin.id and role_update.role != "admin":
        raise HTTPException(status_code=400, detail="Admin cannot remove their own admin privileges")

    target_user.role = role_update.role
    db.commit()
    db.refresh(target_user)
    return target_user

@app.delete("/users/{username}")
def delete_user(username: str, current_admin: UserDB = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    target_user = get_user_by_username(db, username)
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found")
        
    if target_user.id == current_admin.id:
        raise HTTPException(status_code=400, detail="Admin cannot delete their own account")

    db.delete(target_user)
    db.commit()
    return {"status": "success", "message": f"User {username} deleted"}
