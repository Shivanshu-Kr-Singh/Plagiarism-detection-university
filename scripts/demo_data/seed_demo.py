# ruff: noqa: E501
"""Fill a running stack with a demo class: one instructor, one course, one assignment, 50 students.

Everything goes through the application's own API: accounts are created by the
admin, each student enrols and uploads their paper, and the similarity reports
are produced by the real background job. Only the optional wipe and the final
timestamp spreading touch the database directly.

Usage (from the repository root, with ``docker compose up`` running)::

    python scripts/demo_data/seed_demo.py --wipe --yes

Without ``--wipe`` the class is added next to whatever data exists. The wipe
deletes ALL instructors, students, offerings, enrollments, assignments,
submissions and similarity reports, plus uploaded files and reports. Admins,
TAs and the course catalog are kept.
"""

import argparse
import random
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).parent))
from papers import generate_class  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
PASSWORD = "demo-pass-123"
ADMIN = ("admin_user", "admin_hash")
INSTRUCTOR = {
    "username": "prof_meera",
    "name": "Dr. Meera Iyer",
    "email": "meera.iyer@university.example",
    "department": "Computer Science",
}
COURSE = {
    "course_code": "CS591",
    "course_name": "Research Methods in Computer Science",
    "department": "Computer Science",
}
ASSIGNMENT_TITLE = "Research Paper: Applied AI and Data Systems"

NAMES = [
    "Aarav Sharma",
    "Diya Patel",
    "Rohan Gupta",
    "Ananya Reddy",
    "Vihaan Singh",
    "Isha Nair",
    "Kabir Mehta",
    "Meera Joshi",
    "Arjun Verma",
    "Saanvi Iyer",
    "Aditya Rao",
    "Kiara Bose",
    "Reyansh Kapoor",
    "Tara Menon",
    "Dev Malhotra",
    "Navya Das",
    "Ishaan Khan",
    "Pooja Pillai",
    "Yash Agarwal",
    "Riya Banerjee",
    "Karthik Subramanian",
    "Sneha Kulkarni",
    "Harsh Vardhan",
    "Lakshmi Narayan",
    "Omar Farooq",
    "Fatima Zahra",
    "Liam Fernandes",
    "Sophia D'Souza",
    "Noah Thomas",
    "Emma George",
    "Lucas Pereira",
    "Mia Alvares",
    "Chen Wei",
    "Li Na",
    "Yuki Tanaka",
    "Hana Kim",
    "Minh Nguyen",
    "Linh Tran",
    "Amara Okafor",
    "Kwame Mensah",
    "Zainab Ali",
    "Hassan Raza",
    "Elena Petrova",
    "Dmitri Volkov",
    "Sara Lindberg",
    "Jonas Berg",
    "Camila Rojas",
    "Mateo Silva",
    "Nadia Haddad",
    "Tariq Aziz",
]


def sql(statement: str) -> str:
    """Run SQL inside the database container (uses the container's own root password)."""
    cmd = [
        "docker",
        "compose",
        "exec",
        "-T",
        "db",
        "sh",
        "-c",
        f'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" project_db -N -e "{statement}"',
    ]
    out = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True, check=False, stdin=subprocess.DEVNULL)
    if out.returncode != 0:
        raise SystemExit(
            f"SQL failed: {out.stderr.replace('mysql: [Warning] Using a password on the command line interface can be insecure.', '').strip()}"
        )
    return out.stdout.strip()


def wipe() -> None:
    """Delete every instructor, student and their courses, assignments, submissions and files."""
    print("Wiping instructors, students, offerings, assignments, submissions and reports ...")
    sql(
        "SET FOREIGN_KEY_CHECKS=0;"
        "DELETE FROM similarityreport; DELETE FROM submission; DELETE FROM assignment;"
        "DELETE FROM enrollment; DELETE FROM ta_assignment; DELETE FROM courseoffering;"
        "DELETE FROM useraccount WHERE role IN ('Instructor','Student');"
        "DELETE FROM instructor; DELETE FROM student;"
        "SET FOREIGN_KEY_CHECKS=1;"
    )
    subprocess.run(
        ["docker", "compose", "exec", "-T", "backend", "sh", "-c", "rm -rf /app/data/uploads/* /app/data/reports/*"],
        cwd=REPO,
        check=False,
        stdin=subprocess.DEVNULL,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--api", default="http://localhost:8000")
    parser.add_argument("--seed", type=int, default=11, help="seed of the paper generator")
    parser.add_argument(
        "--wipe", action="store_true", help="delete existing instructors, students and assignments first"
    )
    parser.add_argument("--yes", action="store_true", help="confirm --wipe")
    args = parser.parse_args()
    if args.wipe and not args.yes:
        raise SystemExit("--wipe deletes data. Re-run with --wipe --yes to confirm.")

    papers = generate_class(seed=args.seed, students=len(NAMES))
    api = httpx.Client(base_url=args.api + "/api", timeout=60)

    def login(username: str, password: str) -> dict[str, str]:
        res = api.post("/login", json={"username": username, "password": password})
        res.raise_for_status()
        return {"Authorization": "Bearer " + res.json()["access_token"]}

    if args.wipe:
        wipe()

    admin = login(*ADMIN)

    print("Creating instructor, course and offering ...")
    res = api.post("/admin/create-user", headers=admin, json={**INSTRUCTOR, "password": PASSWORD, "role": "Instructor"})
    res.raise_for_status()
    instructor_id = int(sql(f"SELECT instructor_id FROM instructor WHERE user_id={res.json()['user_id']}"))
    course_id = api.post("/admin/create-course", headers=admin, json=COURSE).raise_for_status().json()["course_id"]
    offering_id = (
        api.post(
            "/admin/create-offering",
            headers=admin,
            json={
                "course_id": course_id,
                "section_id": 1,
                "academic_year": "2025-26",
                "semester": "Spring",
                "instructor_id": instructor_id,
            },
        )
        .raise_for_status()
        .json()["offering_id"]
    )

    teacher = login(INSTRUCTOR["username"], PASSWORD)
    deadline = (datetime.now() + timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S")
    assignment_id = (
        api.post(
            "/instructor/create-assignment",
            headers=teacher,
            json={"offering_id": offering_id, "title": ASSIGNMENT_TITLE, "deadline": deadline, "max_score": 100},
        )
        .raise_for_status()
        .json()["assignment_id"]
    )
    print(f"  course {course_id}, offering {offering_id}, assignment {assignment_id}")

    print(f"Creating {len(NAMES)} students, enrolling them and uploading their papers ...")
    submissions: dict[int, int] = {}
    for paper, name in zip(papers, NAMES, strict=True):
        first, last = name.replace("'", "").lower().split()[0], name.replace("'", "").lower().split()[-1]
        username = f"{first}.{last}"
        res = api.post(
            "/admin/create-user",
            headers=admin,
            json={
                "username": username,
                "password": PASSWORD,
                "role": "Student",
                "name": name,
                "email": f"{username}@university.example",
                "branch": "CSE",
                "batch": 2026,
                "current_year": 4,
                "roll_number": f"2026CS{paper.index:03d}",
            },
        )
        res.raise_for_status()
        user_id = res.json()["user_id"]
        student = login(username, PASSWORD)
        api.post("/student/enroll", headers=student, json={"course_id": course_id}).raise_for_status()
        enrollment_id = int(
            sql(
                f"SELECT e.enrollment_id FROM enrollment e JOIN student s USING(student_id) WHERE s.user_id={user_id} AND e.offering_id={offering_id}"
            )
        )
        api.put(
            "/admin/assign-student-section",
            headers=admin,
            json={"enrollment_id": enrollment_id, "offering_id": offering_id},
        ).raise_for_status()
        res = api.post(
            "/student/submit",
            headers=student,
            data={"assignment_id": assignment_id, "student_id": user_id},
            files={"file": ("research_paper.txt", paper.text().encode("utf-8"), "text/plain")},
        )
        res.raise_for_status()
        submissions[paper.index] = res.json()["submission_id"]
        print(f"  {paper.index:2d}/{len(NAMES)} {name:24} -> submission {submissions[paper.index]}")

    expected = len(NAMES) * (len(NAMES) - 1) // 2
    print(f"Waiting for the similarity job ({expected} pairs) ...")
    started = time.time()
    while time.time() - started < 1800:
        done = int(sql("SELECT COUNT(*) FROM similarityreport"))
        print(f"  {done}/{expected}", end="\r")
        if done >= expected:
            break
        time.sleep(5)
    print()

    print("Spreading submission times over the past week (originals first, copies after their source) ...")
    rng = random.Random(args.seed)
    base = datetime.now() - timedelta(days=6)
    times: dict[int, datetime] = {}
    for paper in papers:
        if paper.parent is None:
            times[paper.index] = base + timedelta(hours=rng.uniform(0, 36))
        else:
            times[paper.index] = times[paper.parent] + timedelta(hours=rng.uniform(2, 40))
    for index, moment in times.items():
        sql(f"UPDATE submission SET submitted_at='{moment:%Y-%m-%d %H:%M:%S}' WHERE submission_id={submissions[index]}")

    print("\nDone. Log in as the instructor and open Collusion Graph:")
    print(f"  username {INSTRUCTOR['username']}   password {PASSWORD}")
    print(
        f"  students: <firstname>.<lastname> / {PASSWORD}  (for example {NAMES[0].split()[0].lower()}.{NAMES[0].split()[1].lower()})"
    )


if __name__ == "__main__":
    main()
