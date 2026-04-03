import streamlit as st
import sqlite3
import hashlib
import pandas as pd
from datetime import datetime
from io import BytesIO

from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.lib.styles import getSampleStyleSheet

DB_NAME = "sawariya_test_portal.db"


# =========================================================
# PAGE SETUP
# =========================================================
st.set_page_config(
    page_title="SAWARIYA INSTITUTE - Test Marks Portal",
    page_icon="📘",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .stApp {
        background: linear-gradient(135deg, #f7f7ff 0%, #eef4ff 35%, #fff4fb 100%);
    }
    .main-title {
        font-size: 42px;
        font-weight: 800;
        background: linear-gradient(90deg, #4f46e5, #db2777, #f97316);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 5px;
    }
    .sub-title {
        color: #475569;
        font-size: 16px;
        margin-bottom: 18px;
    }
    .card {
        background: rgba(255,255,255,0.85);
        border: 1px solid #e7ecff;
        border-radius: 18px;
        padding: 16px;
        box-shadow: 0 10px 28px rgba(15, 23, 42, 0.08);
    }
    .section-title {
        font-size: 22px;
        font-weight: 700;
        color: #1e293b;
        margin-bottom: 8px;
    }
    .tiny {
        color: #64748b;
        font-size: 13px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# =========================================================
# DATABASE
# =========================================================
def get_connection():
    conn = sqlite3.connect(DB_NAME, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def init_db():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("PRAGMA foreign_keys = ON")

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS tests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            test_name TEXT UNIQUE NOT NULL,
            class_name TEXT NOT NULL,
            subject_name TEXT DEFAULT '',
            exam_date TEXT DEFAULT '',
            description TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS test_students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            test_id INTEGER NOT NULL,
            student_name TEXT NOT NULL,
            phone TEXT DEFAULT '',
            marks_obtained REAL DEFAULT 0,
            total_marks REAL DEFAULT 100,
            remarks TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(test_id, student_name),
            FOREIGN KEY(test_id) REFERENCES tests(id) ON DELETE CASCADE
        )
        """
    )

    cur.execute("SELECT 1 FROM admins WHERE username = ?", ("admin",))
    if not cur.fetchone():
        cur.execute(
            "INSERT INTO admins (username, password_hash) VALUES (?, ?)",
            ("admin", hash_password("admin123")),
        )

    conn.commit()
    conn.close()


init_db()


# =========================================================
# HELPERS
# =========================================================
def login(username: str, password: str) -> bool:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT 1 FROM admins WHERE username = ? AND password_hash = ?",
        (username.strip(), hash_password(password.strip())),
    )
    found = cur.fetchone() is not None
    conn.close()
    return found


def get_admin_username() -> str:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT username FROM admins ORDER BY id LIMIT 1")
    row = cur.fetchone()
    conn.close()
    return row["username"] if row else "admin"


def update_admin_credentials(old_password: str, new_username: str, new_password: str):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM admins ORDER BY id LIMIT 1")
    admin = cur.fetchone()

    if not admin:
        conn.close()
        return False, "Admin account not found."

    if admin["password_hash"] != hash_password(old_password.strip()):
        conn.close()
        return False, "Old password is incorrect."

    if not new_username.strip():
        conn.close()
        return False, "Username cannot be empty."

    if len(new_password.strip()) < 4:
        conn.close()
        return False, "New password must be at least 4 characters."

    try:
        cur.execute(
            "UPDATE admins SET username = ?, password_hash = ? WHERE id = ?",
            (new_username.strip(), hash_password(new_password.strip()), admin["id"]),
        )
        conn.commit()
        conn.close()
        return True, "Admin credentials updated successfully."
    except sqlite3.IntegrityError:
        conn.close()
        return False, "This username already exists."


def get_tests():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM tests ORDER BY id DESC")
    rows = cur.fetchall()
    conn.close()
    return rows


def get_test_by_id(test_id: int):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM tests WHERE id = ?", (test_id,))
    row = cur.fetchone()
    conn.close()
    return row


def add_test(test_name: str, class_name: str, subject_name: str, exam_date: str, description: str):
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO tests (test_name, class_name, subject_name, exam_date, description)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                test_name.strip(),
                class_name.strip(),
                subject_name.strip(),
                exam_date.strip(),
                description.strip(),
            ),
        )
        conn.commit()
        conn.close()
        return True, "Test created successfully."
    except sqlite3.IntegrityError:
        return False, "Test name already exists."


def update_test(test_id: int, test_name: str, class_name: str, subject_name: str, exam_date: str, description: str):
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            """
            UPDATE tests
            SET test_name = ?, class_name = ?, subject_name = ?, exam_date = ?, description = ?
            WHERE id = ?
            """,
            (
                test_name.strip(),
                class_name.strip(),
                subject_name.strip(),
                exam_date.strip(),
                description.strip(),
                test_id,
            ),
        )
        conn.commit()
        conn.close()
        return True, "Test updated successfully."
    except sqlite3.IntegrityError:
        return False, "Another test with this name already exists."


def delete_test(test_id: int):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM tests WHERE id = ?", (test_id,))
    conn.commit()
    conn.close()


def get_test_students(test_id: int):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM test_students WHERE test_id = ? ORDER BY student_name",
        (test_id,),
    )
    rows = cur.fetchall()
    conn.close()
    return rows


def add_student_to_test(test_id: int, student_name: str, phone: str, marks_obtained: float, total_marks: float, remarks: str):
    if not student_name.strip():
        return False, "Student name is required."
    if total_marks <= 0:
        return False, "Total marks must be greater than 0."
    if marks_obtained < 0:
        return False, "Marks obtained cannot be negative."

    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO test_students (test_id, student_name, phone, marks_obtained, total_marks, remarks)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (test_id, student_name.strip(), phone.strip(), marks_obtained, total_marks, remarks.strip()),
        )
        conn.commit()
        conn.close()
        return True, "Student added successfully."
    except sqlite3.IntegrityError:
        return False, "This student already exists in this test."


def update_test_student(student_row_id: int, student_name: str, phone: str, marks_obtained: float, total_marks: float, remarks: str):
    if not student_name.strip():
        return False, "Student name is required."
    if total_marks <= 0:
        return False, "Total marks must be greater than 0."
    if marks_obtained < 0:
        return False, "Marks obtained cannot be negative."

    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            """
            UPDATE test_students
            SET student_name = ?, phone = ?, marks_obtained = ?, total_marks = ?, remarks = ?
            WHERE id = ?
            """,
            (student_name.strip(), phone.strip(), marks_obtained, total_marks, remarks.strip(), student_row_id),
        )
        conn.commit()
        conn.close()
        return True, "Student updated successfully."
    except sqlite3.IntegrityError:
        return False, "This student name already exists in this test."


def delete_test_student(student_row_id: int):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM test_students WHERE id = ?", (student_row_id,))
    conn.commit()
    conn.close()


def copy_students_from_previous_test(source_test_id: int, target_test_id: int):
    source_students = get_test_students(source_test_id)
    conn = get_connection()
    cur = conn.cursor()
    added = 0

    for student in source_students:
        try:
            cur.execute(
                """
                INSERT INTO test_students (test_id, student_name, phone, marks_obtained, total_marks, remarks)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    target_test_id,
                    student["student_name"],
                    student["phone"],
                    0,
                    student["total_marks"] if student["total_marks"] > 0 else 100,
                    "",
                ),
            )
            added += 1
        except sqlite3.IntegrityError:
            pass

    conn.commit()
    conn.close()
    return added


def get_student_overall_report(student_name: str):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT
            ts.id,
            ts.student_name,
            ts.phone,
            t.test_name,
            t.class_name,
            t.subject_name,
            t.exam_date,
            ts.marks_obtained,
            ts.total_marks,
            ROUND((ts.marks_obtained * 100.0) / NULLIF(ts.total_marks, 0), 2) AS percentage,
            ts.remarks
        FROM test_students ts
        JOIN tests t ON ts.test_id = t.id
        WHERE ts.student_name = ?
        ORDER BY t.id DESC
        """,
        (student_name,),
    )
    rows = cur.fetchall()
    conn.close()
    return rows


def get_unique_student_names():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT DISTINCT student_name FROM test_students ORDER BY student_name")
    rows = cur.fetchall()
    conn.close()
    return [row["student_name"] for row in rows]


def get_overall_summary():
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("SELECT COUNT(*) AS c FROM tests")
    total_tests = cur.fetchone()["c"]

    cur.execute("SELECT COUNT(*) AS c FROM test_students")
    total_entries = cur.fetchone()["c"]

    cur.execute("SELECT COUNT(DISTINCT student_name) AS c FROM test_students")
    total_unique_students = cur.fetchone()["c"]

    cur.execute(
        """
        SELECT ROUND(AVG((marks_obtained * 100.0) / NULLIF(total_marks, 0)), 2) AS avg_percentage
        FROM test_students
        """
    )
    avg_percentage = cur.fetchone()["avg_percentage"] or 0.0

    conn.close()
    return total_tests, total_entries, total_unique_students, avg_percentage


def get_test_report_df(test_id: int):
    rows = get_test_students(test_id)
    data = []

    for row in rows:
        total = row["total_marks"] or 0
        percentage = round((row["marks_obtained"] * 100.0) / total, 2) if total > 0 else 0.0
        data.append(
            {
                "Row ID": row["id"],
                "Student Name": row["student_name"],
                "Phone": row["phone"],
                "Marks Obtained": row["marks_obtained"],
                "Total Marks": row["total_marks"],
                "Percentage": percentage,
                "Result": "Pass" if percentage >= 33 else "Fail",
                "Remarks": row["remarks"],
            }
        )

    df = pd.DataFrame(data)

    if not df.empty:
        df = df.sort_values(by=["Percentage", "Student Name"], ascending=[False, True]).reset_index(drop=True)
        df["Rank"] = df["Percentage"].rank(method="dense", ascending=False).astype(int)
        df = df[["Rank", "Student Name", "Phone", "Marks Obtained", "Total Marks", "Percentage", "Result", "Remarks", "Row ID"]]

    return df


def get_student_overall_df(student_name: str):
    rows = get_student_overall_report(student_name)
    data = []
    percentages = []

    for row in rows:
        percentage = row["percentage"] if row["percentage"] is not None else 0.0
        percentages.append(percentage)
        data.append(
            {
                "Student Name": row["student_name"],
                "Phone": row["phone"],
                "Test Name": row["test_name"],
                "Class": row["class_name"],
                "Subject": row["subject_name"],
                "Exam Date": row["exam_date"],
                "Marks Obtained": row["marks_obtained"],
                "Total Marks": row["total_marks"],
                "Percentage": percentage,
                "Result": "Pass" if percentage >= 33 else "Fail",
                "Remarks": row["remarks"],
            }
        )

    df = pd.DataFrame(data)
    avg = round(sum(percentages) / len(percentages), 2) if percentages else 0.0
    return df, avg


def get_all_students_overall_summary_df():
    conn = get_connection()
    query = """
        SELECT
            student_name,
            MAX(phone) AS phone,
            COUNT(*) AS tests_count,
            ROUND(AVG((marks_obtained * 100.0) / NULLIF(total_marks, 0)), 2) AS avg_percentage
        FROM test_students
        GROUP BY student_name
        ORDER BY avg_percentage DESC, student_name ASC
    """
    df = pd.read_sql_query(query, conn)
    conn.close()

    if not df.empty:
        df["Overall Rank"] = df["avg_percentage"].rank(method="dense", ascending=False).astype(int)
        df["Result"] = df["avg_percentage"].apply(lambda x: "Pass" if x >= 33 else "Fail")
        df = df.rename(
            columns={
                "student_name": "Student Name",
                "phone": "Phone",
                "tests_count": "Tests Appeared",
                "avg_percentage": "Average Percentage",
            }
        )
        df = df[["Overall Rank", "Student Name", "Phone", "Tests Appeared", "Average Percentage", "Result"]]
    return df


def get_test_topper(test_id: int):
    df = get_test_report_df(test_id)
    if df.empty:
        return None
    return df.iloc[0]


# =========================================================
# PDF HELPERS
# =========================================================
def build_pdf(title: str, subtitle_lines: list, df: pd.DataFrame) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(A4), rightMargin=20, leftMargin=20, topMargin=20, bottomMargin=20)
    styles = getSampleStyleSheet()
    elements = []

    elements.append(Paragraph(f"<b>{title}</b>", styles["Title"]))
    elements.append(Spacer(1, 0.15 * inch))

    for line in subtitle_lines:
        elements.append(Paragraph(line, styles["Normal"]))

    elements.append(Spacer(1, 0.2 * inch))

    if df.empty:
        elements.append(Paragraph("No data available.", styles["Normal"]))
    else:
        table_data = [list(df.columns)] + df.astype(str).values.tolist()
        table = Table(table_data, repeatRows=1)
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4f46e5")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.whitesmoke),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ]
            )
        )
        elements.append(table)

    doc.build(elements)
    pdf = buffer.getvalue()
    buffer.close()
    return pdf


# =========================================================
# SESSION STATE
# =========================================================
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False


# =========================================================
# LOGIN SCREEN
# =========================================================
if not st.session_state.logged_in:
    left, center, right = st.columns([1, 1.3, 1])

    with center:
        st.markdown('<div class="card">', unsafe_allow_html=True)
        st.markdown('<div class="main-title">📘 SAWARIYA INSTITUTE</div>', unsafe_allow_html=True)
        st.markdown('<div class="sub-title">Advanced Test Marks Management Portal</div>', unsafe_allow_html=True)
        st.info("Default Admin Login → Username: admin | Password: admin123")

        with st.form("login_form"):
            username = st.text_input("Admin Username")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Login", use_container_width=True)

            if submitted:
                if login(username, password):
                    st.session_state.logged_in = True
                    st.success("Login successful.")
                    st.rerun()
                else:
                    st.error("Invalid username or password.")

        st.markdown("</div>", unsafe_allow_html=True)

    st.stop()


# =========================================================
# SIDEBAR
# =========================================================
with st.sidebar:
    st.markdown("## 📘 SAWARIYA INSTITUTE")
    st.caption("Admin Panel - Test Marks Portal")

    menu = st.radio(
        "Navigation",
        [
            "Dashboard",
            "Create Test",
            "Manage Tests",
            "Enter Test Marks",
            "Student Reports",
            "Test Reports & Export",
            "Admin Settings",
        ],
    )

    st.divider()
    if st.button("Logout", use_container_width=True):
        st.session_state.logged_in = False
        st.rerun()


# =========================================================
# HEADER
# =========================================================
st.markdown('<div class="main-title">SAWARIYA INSTITUTE</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="sub-title">Phone-friendly colorful portal for test management, marks entry, reports, rank tracking and PDF export</div>',
    unsafe_allow_html=True,
)


# =========================================================
# DASHBOARD
# =========================================================
if menu == "Dashboard":
    total_tests, total_entries, total_unique_students, avg_percentage = get_overall_summary()

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Tests", total_tests)
    m2.metric("Total Marks Entries", total_entries)
    m3.metric("Unique Students", total_unique_students)
    m4.metric("Overall Average %", f"{avg_percentage}%")

    st.write("")

    left, right = st.columns([1.6, 1])

    with left:
        st.markdown("### Recent Tests")
        tests = get_tests()

        if tests:
            rows = []
            for t in tests[:10]:
                topper = get_test_topper(t["id"])
                rows.append(
                    {
                        "Test Name": t["test_name"],
                        "Class": t["class_name"],
                        "Subject": t["subject_name"],
                        "Exam Date": t["exam_date"],
                        "Topper": topper["Student Name"] if topper is not None else "-",
                        "Top %": topper["Percentage"] if topper is not None else "-",
                    }
                )
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        else:
            st.info("No tests created yet.")

    with right:
        st.markdown("### Features")
        st.markdown(
            """
            <div class="card">
            ✅ Admin login<br>
            ✅ Change username/password<br>
            ✅ Create unlimited tests<br>
            ✅ Copy students from previous test<br>
            ✅ Rank & topper calculation<br>
            ✅ Pass/Fail status<br>
            ✅ Test-wise PDF report<br>
            ✅ Overall student PDF report<br>
            ✅ CSV export<br>
            ✅ Mobile-friendly colorful UI
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.write("")
    st.markdown("### Overall Student Ranking")
    overall_df = get_all_students_overall_summary_df()
    if overall_df.empty:
        st.info("No overall ranking available yet.")
    else:
        st.dataframe(overall_df, use_container_width=True, hide_index=True)
        chart_df = overall_df[["Student Name", "Average Percentage"]].head(10).set_index("Student Name")
        st.bar_chart(chart_df)


# =========================================================
# CREATE TEST
# =========================================================
elif menu == "Create Test":
    st.markdown("### Create New Test")
    st.markdown('<div class="card">', unsafe_allow_html=True)

    with st.form("create_test_form"):
        c1, c2 = st.columns(2)
        with c1:
            test_name = st.text_input("Test Name", placeholder="Example: Test 1")
            class_name = st.text_input("Class Name", placeholder="Example: Class 9")
            subject_name = st.text_input("Subject Name", placeholder="Example: Maths")
        with c2:
            exam_date = st.date_input("Exam Date")
            description = st.text_area("Description", placeholder="Chapter test / weekly test / revision test")

        submitted = st.form_submit_button("Create Test", use_container_width=True)

        if submitted:
            if not test_name.strip() or not class_name.strip():
                st.error("Test name and class name are required.")
            else:
                success, msg = add_test(test_name, class_name, subject_name, str(exam_date), description)
                if success:
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

    st.markdown("</div>", unsafe_allow_html=True)


# =========================================================
# MANAGE TESTS
# =========================================================
elif menu == "Manage Tests":
    st.markdown("### Manage Tests")
    tests = get_tests()

    if not tests:
        st.info("No tests available.")
    else:
        for test in tests:
            with st.expander(f"{test['test_name']} | {test['class_name']} | {test['subject_name']}"):
                new_test_name = st.text_input("Edit Test Name", value=test["test_name"], key=f"test_name_{test['id']}")
                c1, c2, c3 = st.columns(3)

                with c1:
                    new_class = st.text_input("Edit Class", value=test["class_name"], key=f"test_class_{test['id']}")
                with c2:
                    new_subject = st.text_input("Edit Subject", value=test["subject_name"], key=f"test_subject_{test['id']}")
                with c3:
                    default_dt = pd.to_datetime(test["exam_date"]).date() if test["exam_date"] else datetime.today().date()
                    new_date = st.date_input("Edit Date", value=default_dt, key=f"test_date_{test['id']}")

                new_desc = st.text_area("Edit Description", value=test["description"] or "", key=f"test_desc_{test['id']}")

                b1, b2 = st.columns(2)
                with b1:
                    if st.button("Update Test", key=f"update_test_{test['id']}", use_container_width=True):
                        success, msg = update_test(test["id"], new_test_name, new_class, new_subject, str(new_date), new_desc)
                        if success:
                            st.success(msg)
                            st.rerun()
                        else:
                            st.error(msg)

                with b2:
                    if st.button("Delete Test", key=f"delete_test_{test['id']}", use_container_width=True):
                        delete_test(test["id"])
                        st.success("Test deleted successfully.")
                        st.rerun()


# =========================================================
# ENTER TEST MARKS
# =========================================================
elif menu == "Enter Test Marks":
    st.markdown("### Enter Test Marks")
    tests = get_tests()

    if not tests:
        st.warning("Please create a test first.")
    else:
        test_map = {
            f"{t['test_name']} | {t['class_name']} | {t['subject_name']} | {t['exam_date']}": t["id"]
            for t in tests
        }

        selected_label = st.selectbox("Select Test", list(test_map.keys()))
        selected_test_id = test_map[selected_label]
        selected_test = get_test_by_id(selected_test_id)

        st.markdown(
            f"""
            <div class="card">
                <div class="section-title">{selected_test['test_name']}</div>
                <div class="tiny">
                    Class: {selected_test['class_name']} |
                    Subject: {selected_test['subject_name']} |
                    Date: {selected_test['exam_date']}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.write("")

        source_options = [t for t in tests if t["id"] != selected_test_id]
        source_map = {
            f"{t['test_name']} | {t['class_name']} | {t['subject_name']} | {t['exam_date']}": t["id"]
            for t in source_options
        }

        c1, c2 = st.columns([1.2, 1])

        with c1:
            st.markdown("#### Copy students from previous test")
            if source_options:
                source_label = st.selectbox("Select Previous Test", list(source_map.keys()))
                if st.button("Add All Students From Previous Test", use_container_width=True):
                    added = copy_students_from_previous_test(source_map[source_label], selected_test_id)
                    st.success(f"{added} students copied successfully.")
                    st.rerun()
            else:
                st.info("No previous test available.")

        with c2:
            st.markdown("#### Add New Student")
            with st.form("add_student_form"):
                student_name = st.text_input("Student Name")
                phone = st.text_input("Phone")
                marks_obtained = st.number_input("Marks Obtained", min_value=0.0, value=0.0, step=1.0)
                total_marks = st.number_input("Total Marks", min_value=1.0, value=100.0, step=1.0)
                remarks = st.text_input("Remarks")
                add_submitted = st.form_submit_button("Add Student", use_container_width=True)

                if add_submitted:
                    success, msg = add_student_to_test(
                        selected_test_id, student_name, phone, marks_obtained, total_marks, remarks
                    )
                    if success:
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)

        st.write("")
        st.markdown("### Current Students & Marks")

        df = get_test_report_df(selected_test_id)

        if df.empty:
            st.info("No students added yet.")
        else:
            search_name = st.text_input("Search Student Name")
            filtered_df = df.copy()
            if search_name.strip():
                filtered_df = filtered_df[
                    filtered_df["Student Name"].str.contains(search_name.strip(), case=False, na=False)
                ]

            show_df = filtered_df.drop(columns=["Row ID"])
            st.dataframe(show_df, use_container_width=True, hide_index=True)

            st.write("")
            st.markdown("### Edit / Delete Student Entry")

            for _, row in filtered_df.iterrows():
                with st.expander(f"Edit: {row['Student Name']} (Rank {row['Rank']})"):
                    with st.form(f"edit_student_{int(row['Row ID'])}"):
                        e1, e2 = st.columns(2)
                        with e1:
                            new_name = st.text_input("Student Name", value=row["Student Name"])
                            new_phone = st.text_input("Phone", value=row["Phone"])
                            new_marks = st.number_input("Marks Obtained", min_value=0.0, value=float(row["Marks Obtained"]), step=1.0)
                        with e2:
                            new_total = st.number_input("Total Marks", min_value=1.0, value=float(row["Total Marks"]), step=1.0)
                            new_remarks = st.text_input("Remarks", value=row["Remarks"])

                        s1, s2 = st.columns(2)
                        with s1:
                            update_submit = st.form_submit_button("Update Student", use_container_width=True)
                        with s2:
                            delete_submit = st.form_submit_button("Delete Student", use_container_width=True)

                        if update_submit:
                            success, msg = update_test_student(
                                int(row["Row ID"]), new_name, new_phone, new_marks, new_total, new_remarks
                            )
                            if success:
                                st.success(msg)
                                st.rerun()
                            else:
                                st.error(msg)

                        if delete_submit:
                            delete_test_student(int(row["Row ID"]))
                            st.success("Student deleted successfully.")
                            st.rerun()


# =========================================================
# STUDENT REPORTS
# =========================================================
elif menu == "Student Reports":
    st.markdown("### Student Reports")

    student_names = get_unique_student_names()

    if not student_names:
        st.info("No student records found.")
    else:
        selected_student = st.selectbox("Select Student", student_names)
        df, avg = get_student_overall_df(selected_student)
        overall_rank_df = get_all_students_overall_summary_df()

        st.markdown('<div class="card">', unsafe_allow_html=True)

        c1, c2, c3 = st.columns(3)
        c1.metric("Average Percentage", f"{avg}%")
        c2.metric("Tests Appeared", len(df))

        if not overall_rank_df.empty:
            rank_row = overall_rank_df[overall_rank_df["Student Name"] == selected_student]
            overall_rank = int(rank_row.iloc[0]["Overall Rank"]) if not rank_row.empty else "-"
            c3.metric("Overall Rank", overall_rank)
        else:
            c3.metric("Overall Rank", "-")

        st.markdown("</div>", unsafe_allow_html=True)
        st.write("")

        if df.empty:
            st.info("No report found for this student.")
        else:
            st.dataframe(df, use_container_width=True, hide_index=True)

            pdf_df = df.copy()
            pdf = build_pdf(
                title=f"Overall Report - {selected_student}",
                subtitle_lines=[
                    "SAWARIYA INSTITUTE",
                    f"Student: {selected_student}",
                    f"Average Percentage: {avg}%",
                    f"Generated On: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                ],
                df=pdf_df,
            )

            st.download_button(
                "Download Overall PDF Report",
                data=pdf,
                file_name=f"{selected_student}_overall_report.pdf",
                mime="application/pdf",
                use_container_width=True,
            )


# =========================================================
# TEST REPORTS & EXPORT
# =========================================================
elif menu == "Test Reports & Export":
    st.markdown("### Test Reports & Export")
    tests = get_tests()

    if not tests:
        st.info("No tests available.")
    else:
        test_map = {
            f"{t['test_name']} | {t['class_name']} | {t['subject_name']} | {t['exam_date']}": t["id"]
            for t in tests
        }

        selected_label = st.selectbox("Select Test for Report", list(test_map.keys()))
        selected_test_id = test_map[selected_label]
        selected_test = get_test_by_id(selected_test_id)
        df = get_test_report_df(selected_test_id)

        st.markdown(
            f"""
            <div class="card">
                <div class="section-title">{selected_test['test_name']}</div>
                <div class="tiny">
                    Class: {selected_test['class_name']} |
                    Subject: {selected_test['subject_name']} |
                    Date: {selected_test['exam_date']}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.write("")

        if df.empty:
            st.info("No students found for this test.")
        else:
            display_df = df.drop(columns=["Row ID"])
            st.dataframe(display_df, use_container_width=True, hide_index=True)

            c1, c2, c3 = st.columns(3)
            c1.metric("Students", len(display_df))
            c2.metric("Average %", round(display_df["Percentage"].mean(), 2))
            c3.metric("Highest %", round(display_df["Percentage"].max(), 2))

            st.bar_chart(display_df.set_index("Student Name")[["Percentage"]])

            csv_data = display_df.to_csv(index=False).encode("utf-8")
            st.download_button(
                "Download Test CSV",
                data=csv_data,
                file_name=f"{selected_test['test_name']}_report.csv",
                mime="text/csv",
                use_container_width=True,
            )

            pdf = build_pdf(
                title=f"Test Report - {selected_test['test_name']}",
                subtitle_lines=[
                    "SAWARIYA INSTITUTE",
                    f"Class: {selected_test['class_name']}",
                    f"Subject: {selected_test['subject_name']}",
                    f"Exam Date: {selected_test['exam_date']}",
                    f"Generated On: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                ],
                df=display_df,
            )

            st.download_button(
                "Download Test PDF",
                data=pdf,
                file_name=f"{selected_test['test_name']}_report.pdf",
                mime="application/pdf",
                use_container_width=True,
            )

        st.write("")
        st.markdown("### Overall Institute Ranking PDF")

        overall_df = get_all_students_overall_summary_df()
        if overall_df.empty:
            st.info("No overall data available.")
        else:
            st.dataframe(overall_df, use_container_width=True, hide_index=True)

            overall_pdf = build_pdf(
                title="Overall Student Ranking Report",
                subtitle_lines=[
                    "SAWARIYA INSTITUTE",
                    f"Generated On: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                ],
                df=overall_df,
            )

            st.download_button(
                "Download Overall Ranking PDF",
                data=overall_pdf,
                file_name="overall_student_ranking_report.pdf",
                mime="application/pdf",
                use_container_width=True,
            )


# =========================================================
# ADMIN SETTINGS
# =========================================================
elif menu == "Admin Settings":
    st.markdown("### Admin Settings")
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.write(f"Current Admin Username: **{get_admin_username()}**")

    with st.form("admin_update_form"):
        old_password = st.text_input("Current Password", type="password")
        new_username = st.text_input("New Username", value=get_admin_username())
        new_password = st.text_input("New Password", type="password")

        submitted = st.form_submit_button("Update Credentials", use_container_width=True)

        if submitted:
            success, msg = update_admin_credentials(old_password, new_username, new_password)
            if success:
                st.success(msg)
                st.rerun()
            else:
                st.error(msg)

    st.markdown("</div>", unsafe_allow_html=True)
