
import os
import json
import uuid
import sqlite3
import jwt

from datetime import datetime, timedelta, timezone
from typing import Literal

from dotenv import load_dotenv
from pwdlib import PasswordHash
from pydantic import BaseModel, Field
from fastapi import APIRouter, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from backend.database import get_connection

load_dotenv()

SECRET_KEY = os.environ["JWT_SECRET"]
ALGORITHM = "HS256"

router = APIRouter()
security = HTTPBearer()
password_hash = PasswordHash.recommended()


class Profile(BaseModel):
    address: str = ""
    city: str
    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    allergens: list[str] = Field(default_factory=list)
    budget: float = Field(default=500, gt=0, le=100000)


class Signup(Profile):
    name: str
    email: str
    password: str = Field(min_length=8, max_length=128)


class Login(BaseModel):
    email: str
    password: str


def create_token(user_id):
    payload = {
        "sub": user_id,
        "exp": datetime.now(timezone.utc) + timedelta(hours=24)
    }

    return jwt.encode(
        payload,
        SECRET_KEY,
        algorithm=ALGORITHM
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    try:
        payload = jwt.decode(
            credentials.credentials,
            SECRET_KEY,
            algorithms=[ALGORITHM],
            options={"require": ["sub", "exp"]}
        )

        user_id = payload["sub"]

    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token"
        )

    conn = get_connection()

    user = conn.execute(
        "SELECT * FROM users WHERE id = ?",
        (user_id,)
    ).fetchone()

    conn.close()

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="User not found"
        )

    result = dict(user)
    result.pop("password")
    result["allergens"] = json.loads(result["allergens"])

    return result


@router.post("/api/signup")
def signup(user: Signup):

    user_id = str(uuid.uuid4())
    hashed_password = password_hash.hash(user.password)

    conn = get_connection()

    try:
        conn.execute("""
            INSERT INTO users
            (id, name, email, password, address,
             city, diet, allergens, budget)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            user_id,
            user.name,
            user.email.strip().lower(),
            hashed_password,
            user.address,
            user.city,
            user.diet,
            json.dumps(user.allergens),
            user.budget
        ))

        conn.commit()

    except sqlite3.IntegrityError:
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    finally:
        conn.close()

    return {
        "message": "Signup successful",
        "token": create_token(user_id)
    }


@router.post("/api/login")
def login(user: Login):

    conn = get_connection()

    record = conn.execute(
        "SELECT * FROM users WHERE email = ?",
        (user.email.strip().lower(),)
    ).fetchone()

    conn.close()

    if record is None or not password_hash.verify(
        user.password, record["password"]
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    return {
        "message": "Login successful",
        "token": create_token(record["id"])
    }


@router.get("/api/profile")
def profile(user=Depends(get_current_user)):
    return user


@router.put("/api/profile")
def update_profile(
    profile: Profile,
    user=Depends(get_current_user)
):
    conn = get_connection()

    conn.execute("""
        UPDATE users
        SET address=?, city=?, diet=?, allergens=?, budget=?
        WHERE id=?
    """, (
        profile.address,
        profile.city,
        profile.diet,
        json.dumps(profile.allergens),
        profile.budget,
        user["id"]
    ))

    conn.commit()
    conn.close()

    return {"message": "Profile updated"}


@router.post("/api/eval/token")
def evaluation_token(profile: Profile):

    user_id = str(uuid.uuid4())

    conn = get_connection()

    conn.execute("""
        INSERT INTO users
        (id, name, email, password, address,
         city, diet, allergens, budget)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        user_id,
        "Evaluation User",
        f"{user_id}@eval.local",
        password_hash.hash(uuid.uuid4().hex),
        profile.address,
        profile.city,
        profile.diet,
        json.dumps(profile.allergens),
        profile.budget
    ))

    conn.commit()
    conn.close()

    return {
        "token": create_token(user_id)
    }
