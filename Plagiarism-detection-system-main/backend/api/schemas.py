from pydantic import BaseModel
from typing import Optional

class UserLogin(BaseModel):
    username: str
    password: str

class LoginResponse(BaseModel):
    message: str
    user_id: int
    role: str

class GradeSubmissionRequest(BaseModel):
    submission_id: int
    score: float
    ta_user_id: Optional[int] = None  # user_id of the TA/instructor grading

class GradeResponse(BaseModel):
    message: str
    submission_id: int
    score: float

class CreateUserRequest(BaseModel):
    username: str
    password: str
    role: str
    name: str
    email: str
    department: Optional[str] = None
    branch: Optional[str] = None
    program: Optional[str] = None
    batch: Optional[int] = None
    current_year: Optional[int] = None
    roll_number: Optional[str] = None

class CreateCourseRequest(BaseModel):
    course_name: str
    course_code: str
    department: str

class CreateCourseOfferingRequest(BaseModel):
    course_id: int
    section_id: int
    academic_year: str
    semester: str
    instructor_id: int

class AssignTARequest(BaseModel):
    offering_id: int
    ta_id: int
    group_no: str

class CreateAssignmentRequest(BaseModel):
    offering_id: int
    title: str
    deadline: str
    max_score: Optional[float] = None
    plagiarism_threshold: Optional[float] = None

class ModifyAssignmentRequest(BaseModel):
    title: Optional[str] = None
    plagiarism_threshold: Optional[float] = None
    deadline: Optional[str] = None

class EnrollCourseRequest(BaseModel):
    """Student registers interest in a generic course. Section assigned by Admin later."""
    course_id: int
    user_id: int

class AdminAssignSectionRequest(BaseModel):
    """Admin places a pending student enrollment into a specific section/offering."""
    enrollment_id: int
    offering_id: int

class AdminAssignTASectionRequest(BaseModel):
    """Admin assigns a TA to a course offering (section). TA can have multiple."""
    ta_id: int
    offering_id: int

class InstructorAssignGroupRequest(BaseModel):
    """Instructor assigns a group number to a student or TA."""
    enrollment_id: int
    group_no: int

class InstructorAssignTAGroupRequest(BaseModel):
    """Instructor assigns a group number to a TA assignment."""
    ta_assignment_id: int
    group_no: int

# ── Password Change Schemas ──

class ChangePasswordRequest(BaseModel):
    """User changes their own password — requires current password verification."""
    user_id: int
    current_password: str
    new_password: str

class AdminChangePasswordRequest(BaseModel):
    """Admin changes any user's password without knowing the old one."""
    target_username: str
    new_password: str
