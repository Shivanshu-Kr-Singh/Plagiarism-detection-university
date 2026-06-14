from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# We will import these routers as we build them out in the next steps.
from .routes_auth import router as auth_router
from .routes_admin import router as admin_router
from .routes_instructor import router as instructor_router
from .routes_ta import router as ta_router
from .routes_student import router as student_router

app = FastAPI(
    title="Plagiarism LMS API",
    description="Backend for the University LMS with ML-based Plagiarism Detection",
    version="1.0.0"
)

# Configure CORS settings to allow frontend to communicate with our API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # Explicit frontend origin required when allow_credentials=True
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def read_root():
    return {"message": "Welcome to the Plagiarism LMS API. The system is running."}

# Included Routers (commented out until the respective files contain APIRouter instances)
app.include_router(auth_router, prefix="/api", tags=["Authentication"])
app.include_router(admin_router, prefix="/api/admin", tags=["Admin"])
app.include_router(instructor_router, prefix="/api/instructor", tags=["Instructor"])
app.include_router(ta_router, prefix="/api/ta", tags=["Teaching Assistant"])
app.include_router(student_router, prefix="/api/student", tags=["Student"])
