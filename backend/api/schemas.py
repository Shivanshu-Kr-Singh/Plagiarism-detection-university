
from pydantic import BaseModel, Field


class UserLogin(BaseModel):
    username: str
    password: str

class LoginResponse(BaseModel):
    message: str
    user_id: int
    role: str
    access_token: str
    token_type: str = "bearer"

class GradeSubmissionRequest(BaseModel):
    submission_id: int
    score: float
    ta_user_id: int | None = None  # user_id of the TA/instructor grading

class GradeResponse(BaseModel):
    message: str
    submission_id: int
    score: float

class CreateUserRequest(BaseModel):
    username: str
    password: str = Field(min_length=8, max_length=72)
    role: str
    name: str
    email: str
    department: str | None = None
    branch: str | None = None
    program: str | None = None
    batch: int | None = None
    current_year: int | None = None
    roll_number: str | None = None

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
    max_score: float | None = None
    plagiarism_threshold: float | None = None

class ModifyAssignmentRequest(BaseModel):
    title: str | None = None
    plagiarism_threshold: float | None = None
    deadline: str | None = None

class EnrollCourseRequest(BaseModel):
    """Student registers interest in a generic course. Section assigned by Admin later."""
    course_id: int
    user_id: int | None = None  # ignored for students: the token decides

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
    new_password: str = Field(min_length=8, max_length=72)

class AdminChangePasswordRequest(BaseModel):
    """Admin changes any user's password without knowing the old one."""
    target_username: str
    new_password: str = Field(min_length=8, max_length=72)
