from fastapi import APIRouter, Depends, HTTPException, status
from mysql.connector import MySQLConnection
from .database import get_db
from .schemas import UserLogin, LoginResponse, ChangePasswordRequest

router = APIRouter()

@router.post("/login", response_model=LoginResponse)
def login(user_credentials: UserLogin, db: MySQLConnection = Depends(get_db)):
    """
    Validates username and password against the useraccount table.
    Returns the user's ID and role upon successful authentication.
    """
    cursor = db.cursor(dictionary=True)
    try:
        # NOTE: For a production application, you should compare hashed passwords 
        # using a library like passlib and bcrypt rather than raw text matching.
        query = "SELECT user_id, role FROM useraccount WHERE username = %s AND password_hash = %s"
        cursor.execute(query, (user_credentials.username, user_credentials.password))
        user = cursor.fetchone()
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid credentials",
                headers={"WWW-Authenticate": "Bearer"},
            )
            
        return LoginResponse(
            message="Login successful",
            user_id=user['user_id'],
            role=user['role']
        )
    except Exception as e:
        # Catch unexpected errors to prevent server crash and return generic error 500
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred during login: {str(e)}"
        )
    finally:
        cursor.close()


@router.put("/change-password")
def change_password(req: ChangePasswordRequest, db: MySQLConnection = Depends(get_db)):
    """
    Allows a user to change their own password.
    Requires current password verification before updating.
    """
    cursor = db.cursor(dictionary=True)
    try:
        # Verify current password
        cursor.execute(
            "SELECT user_id FROM useraccount WHERE user_id = %s AND password_hash = %s",
            (req.user_id, req.current_password)
        )
        user = cursor.fetchone()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Current password is incorrect."
            )

        # Update to new password
        cursor.execute(
            "UPDATE useraccount SET password_hash = %s WHERE user_id = %s",
            (req.new_password, req.user_id)
        )
        db.commit()
        return {"message": "Password updated successfully."}
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to update password: {str(e)}")
    finally:
        cursor.close()
