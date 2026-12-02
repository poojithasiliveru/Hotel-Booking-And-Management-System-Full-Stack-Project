
import os
from datetime import datetime, timedelta
from functools import wraps

from flask import Flask, request, jsonify, session
from flask_cors import CORS
from dotenv import load_dotenv
from database import get_db_connection
from werkzeug.security import generate_password_hash, check_password_hash

load_dotenv()

app = Flask(__name__)

app.config["SECRET_KEY"] = os.getenv("FLASK_SECRET_KEY")
app.config["SESSION_COOKIE_NAME"] = "session"
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = False
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=2)

CORS(
    app,
    supports_credentials=True,
    origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type"]
)

@app.after_request
def after_request(response):
    print("Response Status:", response.status_code)
    print("Response Headers:", response.headers)
    return response


def admin_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "role" not in session:
            return jsonify({"message": "Please login first"}), 401

        if session.get("role") != "admin":
            return jsonify({"message": "Admin access required"}), 403

        return function(*args, **kwargs)

    return wrapper

def main_admin_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):

        if "admin_id" not in session:
            return jsonify({"message": "Please login first"}), 401

        if session.get("admin_role") != "main_admin":
            return jsonify({
                "message": "Only Main Admin can manage admins"
            }), 403

        return function(*args, **kwargs)

    return wrapper

def user_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "role" not in session:
            return jsonify({"message": "Please login first"}), 401

        if session.get("role") != "user":
            return jsonify({"message": "User access required"}), 403

        return function(*args, **kwargs)

    return wrapper

# HOME ROUTE
@app.route("/")
def home():
    return jsonify({"message": "Hotel Management Backend Running"})


# TEST DATABASE CONNECTION
@app.route("/test-db")
def test_db():
    db = get_db_connection()

    if db:
        db.close()
        return jsonify({"message": "Database Connected Successfully"})

    return jsonify({"message": "Database Connection Failed"}), 500

# CHECK LOGIN SESSION
@app.route("/auth/me", methods=["GET"])
def get_current_user():

    # ADMIN SESSION
    if "admin_id" in session:
        return jsonify({
            "admin_id": session["admin_id"],
            "username": session["username"],
            "email": session["email"],
            "role": "admin",
            "admin_role": session.get("admin_role")
        }), 200

    # USER SESSION
    if "user_id" in session:
        return jsonify({
            "user_id": session["user_id"],
            "username": session["username"],
            "email": session["email"],
            "role": "user"
        }), 200

    return jsonify({
        "message": "User not logged in"
    }), 401


# USER REGISTRATION
@app.route("/user/register", methods=["POST"])
def user_register():

    data = request.get_json()

    username = data.get("username")
    email = data.get("email")
    password = data.get("password")

    if not username or not email or not password:
        return jsonify({"message": "All fields are required"}), 400

    db = get_db_connection()
    cursor = db.cursor()

    hashed_password = generate_password_hash(password)

    query = """
        INSERT INTO users (username, email, password)
        VALUES (%s, %s, %s)
    """

    try:
        cursor.execute(query, (username, email, hashed_password))
        db.commit()

        return jsonify({"message": "User Registered Successfully"})

    except Exception as error:
        db.rollback()
        return jsonify({"message": "Registration Failed", "error": str(error)}), 400

    finally:
        cursor.close()
        db.close()

# ADMIN REGISTRATION - Only logged-in admin can create another admin
@app.route("/admin/register", methods=["POST"])
@admin_required
def admin_register():

    data = request.get_json() or {}

    username = data.get("username", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not username or not email or not password:
        return jsonify({"message": "All fields are required"}), 400

    if len(password) < 8:
        return jsonify({"message": "Password must contain at least 8 characters"}), 400

    db = get_db_connection()
    cursor = db.cursor()

    hashed_password = generate_password_hash(password)

    query = """
        INSERT INTO admins (username, email, password)
        VALUES (%s, %s, %s)
    """

    try:
        cursor.execute(query, (username, email, hashed_password))
        db.commit()

        return jsonify({
            "message": "New Admin Registered Successfully"
        }), 201

    except Exception as error:
        db.rollback()
        return jsonify({
            "message": "Admin Registration Failed. Email may already exist."
        }), 400

    finally:
        cursor.close()
        db.close()

# CREATE NEW ADMIN
@app.route("/admin/create-admin", methods=["POST"])
@main_admin_required
def create_admin():

    data = request.get_json()

    username = data.get("username")
    email = data.get("email", "").strip().lower()
    password = data.get("password")

    if not username or not email or not password:
        return jsonify({"message": "All fields are required"}), 400

    if len(password) < 8:
        return jsonify({"message": "Password must contain at least 8 characters"}), 400

    db = get_db_connection()
    cursor = db.cursor()

    hashed_password = generate_password_hash(password)

    try:
        query = """
            INSERT INTO admins (username, email, password)
            VALUES (%s, %s, %s)
        """

        cursor.execute(query, (username, email, hashed_password))
        db.commit()

        return jsonify({
            "message": "New Admin Created Successfully"
        }), 201

    except Exception:
        db.rollback()
        return jsonify({
            "message": "Admin creation failed. Email may already exist."
        }), 400

    finally:
        cursor.close()
        db.close()



# GET ALL ADMINS
@app.route("/admin/admins", methods=["GET"])
@main_admin_required
def get_all_admins():

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    try:
        query = """
            SELECT admin_id, username, email, admin_role
            FROM admins
            ORDER BY admin_id DESC
        """

        cursor.execute(query)
        admins = cursor.fetchall()

        return jsonify(admins), 200

    finally:
        cursor.close()
        db.close()



# UPDATE ADMIN
@app.route("/admin/admins/<int:admin_id>", methods=["PUT"])
@main_admin_required
def update_admin(admin_id):

    data = request.get_json()

    username = data.get("username")
    email = data.get("email", "").strip().lower()

    if not username or not email:
        return jsonify({"message": "All fields are required"}), 400

    db = get_db_connection()
    cursor = db.cursor()

    try:
        cursor.execute(
            """
            UPDATE admins
            SET username = %s, email = %s
            WHERE admin_id = %s
            """,
            (username, email, admin_id)
        )

        db.commit()

        if cursor.rowcount == 0:
            return jsonify({"message": "Admin not found or no changes made"}), 404

        return jsonify({
            "message": "Admin updated successfully"
        }), 200

    except Exception:
        db.rollback()
        return jsonify({
            "message": "Email already exists or update failed"
        }), 400

    finally:
        cursor.close()
        db.close()



# DELETE ADMIN
@app.route("/admin/admins/<int:admin_id>", methods=["DELETE"])
@main_admin_required
def delete_admin(admin_id):

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    try:
        cursor.execute(
            "SELECT admin_id, admin_role FROM admins WHERE admin_id = %s",
            (admin_id,)
        )

        admin = cursor.fetchone()

        if not admin:
            return jsonify({"message": "Admin not found"}), 404

        # Main Admin cannot be deleted
        if admin["admin_role"] == "main_admin":
            return jsonify({
                "message": "Main Admin cannot be deleted"
            }), 403

        # Prevent self deletion
        if session.get("admin_id") == admin_id:
            return jsonify({
                "message": "You cannot delete your own account"
            }), 403

        # Main Admin can delete Sub Admin
        cursor.execute(
            "DELETE FROM admins WHERE admin_id = %s",
            (admin_id,)
        )

        db.commit()

        return jsonify({
            "message": "Sub Admin deleted successfully"
        }), 200

    except Exception:
        db.rollback()
        return jsonify({
            "message": "Admin deletion failed"
        }), 400

    finally:
        cursor.close()
        db.close()



from flask import request, jsonify, session
from werkzeug.security import check_password_hash
from database import get_db_connection


@app.route("/user/login", methods=["POST"])
def user_login():

    db = None
    cursor = None

    try:
        data = request.get_json(silent=True)

        if not data:
            return jsonify({
                "message": "Invalid request data"
            }), 400

        email = data.get("email", "").strip().lower()
        password = data.get("password", "")

        if not email or not password:
            return jsonify({
                "message": "Email and password are required"
            }), 400

        # Database connection
        db = get_db_connection()

        if db is None:
            return jsonify({
                "message": "Database connection failed"
            }), 500

        cursor = db.cursor(dictionary=True)

        # Find user
        cursor.execute(
            "SELECT * FROM users WHERE LOWER(email) = %s",
            (email,)
        )

        user = cursor.fetchone()

        # Validate credentials
        if not user:
            return jsonify({
                "message": "User email not found"
            }), 401

        if not check_password_hash(user["password"], password):
            return jsonify({
                "message": "Incorrect password"
            }), 401

        # Create Flask session
        session.clear()
        session.permanent = True

        session["user_id"] = user["user_id"]
        session["email"] = user["email"]
        session["username"] = user["username"]
        session["role"] = "user"

        print("User Login Successful:", user["email"])
        print("Session Data:", dict(session))

        return jsonify({
            "message": "User Login Successful",
            "user_id": user["user_id"],
            "email": user["email"],
            "username": user["username"],
            "role": "user"
        }), 200

    except Exception as error:
        print("User Login Error:", error)

        return jsonify({
            "message": "Something went wrong during login"
        }), 500

    finally:
        if cursor:
            cursor.close()

        if db:
            db.close()


# ADMIN LOGIN
@app.route("/admin/login", methods=["POST"])
def admin_login():

    data = request.get_json()

    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not email or not password:
        return jsonify({"message": "All fields are required"}), 400

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    try:
        cursor.execute(
            "SELECT * FROM admins WHERE email = %s",
            (email,)
        )

        admin = cursor.fetchone()

        if admin and check_password_hash(admin["password"], password):

            session.clear()
            session.permanent = True

            session["admin_id"] = admin["admin_id"]
            session["email"] = admin["email"]
            session["username"] = admin["username"]
            session["role"] = "admin"
            session["admin_role"] = admin["admin_role"]

            return jsonify({
                "message": "Admin Login Successful",
                "admin_id": admin["admin_id"],
                "email": admin["email"],
                "username": admin["username"],
                "role": "admin",
                "admin_role": admin["admin_role"]
            }), 200

        return jsonify({
            "message": "Invalid admin email or password"
        }), 401

    finally:
        cursor.close()
        db.close()


# ADMIN DASHBOARD STATISTICS
@app.route("/admin/dashboard-stats", methods=["GET"])
@admin_required
def admin_dashboard_stats():

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    try:
        query = """
            SELECT
                (SELECT COUNT(*) FROM rooms) AS total_rooms,
                (SELECT COUNT(*) FROM bookings) AS total_bookings,
                (SELECT COUNT(*) FROM users) AS total_users,
                (
                    SELECT COALESCE(SUM(total_price), 0)
                    FROM bookings
                    WHERE LOWER(status) != 'cancelled'
                ) AS total_revenue
        """

        cursor.execute(query)
        stats = cursor.fetchone()

        return jsonify(stats), 200

    except Exception as e:
        return jsonify({"message": str(e)}), 500

    finally:
        cursor.close()
        db.close()


# =========================
# ADMIN - VIEW ALL ROOMS
# =========================
@app.route("/admin/rooms", methods=["GET"])
def admin_get_rooms():

    db = get_db_connection()

    if not db:
        return jsonify({"message": "Database connection failed"}), 500

    cursor = db.cursor(dictionary=True)

    try:
        cursor.execute("SELECT * FROM rooms ORDER BY room_id DESC")
        rooms = cursor.fetchall()

        return jsonify(rooms), 200

    finally:
        cursor.close()
        db.close()


# =========================
# ADMIN - ADD ROOM
# =========================
@app.route("/admin/rooms", methods=["POST"])
@admin_required
def admin_add_room():

    data = request.get_json()

    if not data:
        return jsonify({"message": "No input data"}), 400

    property_name = data.get("property_name")
    image_url = data.get("image_url")
    location = data.get("location")
    property_type = data.get("property_type")
    description = data.get("description")
    price_per_night = data.get("price_per_night")

    if not all([property_name, location, property_type, price_per_night]):
        return jsonify({"message": "All required fields are needed"}), 400

    db = get_db_connection()

    if not db:
        return jsonify({"message": "Database connection failed"}), 500

    cursor = db.cursor()

    try:
        query = """
            INSERT INTO rooms
            (property_name, image_url, location, property_type,
             description, price_per_night)
            VALUES (%s, %s, %s, %s, %s, %s)
        """

        cursor.execute(query, (
            property_name,
            image_url,
            location,
            property_type,
            description,
            price_per_night
        ))

        db.commit()

        return jsonify({
            "message": "Room Added Successfully",
            "room_id": cursor.lastrowid
        }), 201

    except Exception as error:
        db.rollback()
        return jsonify({"message": str(error)}), 500

    finally:
        cursor.close()
        db.close()


# =========================
# ADMIN - UPDATE ROOM
# =========================
@app.route("/admin/rooms/<int:room_id>", methods=["PUT"])
@admin_required
def admin_update_room(room_id):

    data = request.get_json()

    if not data:
        return jsonify({"message": "No input data"}), 400

    property_name = data.get("property_name")
    image_url = data.get("image_url")
    location = data.get("location")
    property_type = data.get("property_type")
    description = data.get("description")
    price_per_night = data.get("price_per_night")

    if not all([property_name, location, property_type, price_per_night]):
        return jsonify({"message": "All required fields are needed"}), 400

    db = get_db_connection()

    if not db:
        return jsonify({"message": "Database connection failed"}), 500

    cursor = db.cursor()

    try:
        query = """
            UPDATE rooms
            SET property_name = %s,
                image_url = %s,
                location = %s,
                property_type = %s,
                description = %s,
                price_per_night = %s
            WHERE room_id = %s
        """

        cursor.execute(query, (
            property_name,
            image_url,
            location,
            property_type,
            description,
            price_per_night,
            room_id
        ))

        db.commit()

        if cursor.rowcount == 0:
            return jsonify({"message": "Room not found"}), 404

        return jsonify({"message": "Room Updated Successfully"}), 200

    except Exception as error:
        db.rollback()
        return jsonify({"message": str(error)}), 500

    finally:
        cursor.close()
        db.close()


# =========================
# ADMIN - DELETE ROOM
# =========================
@app.route("/admin/rooms/<int:room_id>", methods=["DELETE"])
@admin_required
def admin_delete_room(room_id):

    db = get_db_connection()

    if not db:
        return jsonify({"message": "Database connection failed"}), 500

    cursor = db.cursor()

    try:
        cursor.execute(
            "DELETE FROM rooms WHERE room_id = %s",
            (room_id,)
        )

        if cursor.rowcount == 0:
            return jsonify({"message": "Room not found"}), 404

        db.commit()

        return jsonify({"message": "Room Deleted Successfully"}), 200

    except Exception as error:
        db.rollback()
        return jsonify({"message": str(error)}), 500

    finally:
        cursor.close()
        db.close()



from flask import request, jsonify
from database import get_db_connection
from datetime import datetime


# CREATE USER BOOKING
@app.route("/user/bookings", methods=["POST"])
@user_required
def create_booking():

    data = request.get_json() or {}

    user_id = session.get("user_id")

    room_id = data.get("room_id")
    check_in = data.get("check_in")
    check_out = data.get("check_out")
    guests = data.get("guests")

    if not all([room_id, check_in, check_out, guests]):
        return jsonify({
            "status": "error",
            "message": "All booking fields are required"
        }), 400

    try:
        room_id = int(room_id)
        guests = int(guests)

        if room_id < 1:
            return jsonify({
                "status": "error",
                "message": "Invalid room ID"
            }), 400

        check_in_date = datetime.strptime(
            check_in, "%Y-%m-%d"
        ).date()

        check_out_date = datetime.strptime(
            check_out, "%Y-%m-%d"
        ).date()

        if check_out_date <= check_in_date:
            return jsonify({
                "status": "error",
                "message": "Check-out must be after check-in"
            }), 400

        if guests < 1:
            return jsonify({
                "status": "error",
                "message": "Guests must be at least 1"
            }), 400

    except (ValueError, TypeError):
        return jsonify({
            "status": "error",
            "message": "Invalid booking details"
        }), 400

    connection = get_db_connection()

    if connection is None:
        return jsonify({
            "status": "error",
            "message": "Database connection failed"
        }), 500

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            "SELECT price_per_night FROM rooms WHERE room_id = %s",
            (room_id,)
        )

        room = cursor.fetchone()

        if not room:
            return jsonify({
                "status": "error",
                "message": "Room not found"
            }), 404

        nights = (check_out_date - check_in_date).days

        total_price = float(room["price_per_night"]) * nights

        cursor.execute("""
            INSERT INTO bookings
            (user_id, room_id, check_in, check_out,
             guests, total_price, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (
            user_id,
            room_id,
            check_in_date,
            check_out_date,
            guests,
            total_price,
            "Pending"
        ))

        connection.commit()

        return jsonify({
            "status": "success",
            "message": "Booking created successfully",
            "booking_id": cursor.lastrowid,
            "total_price": total_price
        }), 201

    except Exception as error:
        connection.rollback()
        print("Booking Error:", error)

        return jsonify({
            "status": "error",
            "message": "Unable to create booking"
        }), 500

    finally:
        cursor.close()
        connection.close()

# GET LOGGED-IN USER BOOKINGS
@app.route("/user/bookings", methods=["GET"])
@user_required
def get_user_bookings():

    user_id = session.get("user_id")

    connection = get_db_connection()

    if connection is None:
        return jsonify({
            "message": "Database connection failed"
        }), 500

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT
                b.booking_id,
                b.check_in,
                b.check_out,
                b.guests,
                b.total_price,
                b.status,
                r.property_name,
                r.location,
                r.image_url,
                r.property_type,
                r.price_per_night,
                u.username,
                u.email
            FROM bookings b
            JOIN users u ON b.user_id = u.user_id
            JOIN rooms r ON b.room_id = r.room_id
            WHERE b.user_id = %s
            ORDER BY b.booking_id DESC
        """, (user_id,))

        bookings = cursor.fetchall()

        for booking in bookings:
            booking["check_in"] = booking["check_in"].strftime("%Y-%m-%d")
            booking["check_out"] = booking["check_out"].strftime("%Y-%m-%d")
            booking["total_price"] = float(booking["total_price"])
            booking["price_per_night"] = float(booking["price_per_night"])

        return jsonify(bookings), 200

    except Exception as error:
        print("Get Bookings Error:", error)

        return jsonify({
            "message": "Unable to fetch bookings"
        }), 500

    finally:
        cursor.close()
        connection.close()

# UPDATE USER BOOKING
@app.route("/user/bookings/<int:booking_id>", methods=["PUT"])
@user_required
def update_user_booking(booking_id):

    data = request.get_json() or {}

    user_id = session.get("user_id")

    check_in = data.get("check_in")
    check_out = data.get("check_out")
    guests = data.get("guests")

    if not all([check_in, check_out, guests]):
        return jsonify({
            "status": "error",
            "message": "All booking fields are required"
        }), 400

    try:
        check_in_date = datetime.strptime(
            check_in, "%Y-%m-%d"
        ).date()

        check_out_date = datetime.strptime(
            check_out, "%Y-%m-%d"
        ).date()

        guests = int(guests)

        if check_out_date <= check_in_date or guests < 1:
            return jsonify({
                "status": "error",
                "message": "Invalid booking dates or guests"
            }), 400

    except (ValueError, TypeError):
        return jsonify({
            "status": "error",
            "message": "Invalid booking details"
        }), 400

    connection = get_db_connection()

    if connection is None:
        return jsonify({
            "message": "Database connection failed"
        }), 500

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT b.booking_id, r.price_per_night
            FROM bookings b
            JOIN rooms r ON b.room_id = r.room_id
            WHERE b.booking_id = %s AND b.user_id = %s
        """, (booking_id, user_id))

        booking = cursor.fetchone()

        if not booking:
            return jsonify({
                "status": "error",
                "message": "Booking not found"
            }), 404

        nights = (check_out_date - check_in_date).days

        total_price = float(
            booking["price_per_night"]
        ) * nights

        cursor.execute("""
            UPDATE bookings
            SET check_in = %s,
                check_out = %s,
                guests = %s,
                total_price = %s
            WHERE booking_id = %s AND user_id = %s
        """, (
            check_in_date,
            check_out_date,
            guests,
            total_price,
            booking_id,
            user_id
        ))

        connection.commit()

        return jsonify({
            "status": "success",
            "message": "Booking updated successfully",
            "total_price": total_price
        }), 200

    except Exception as error:
        connection.rollback()
        print("Update Booking Error:", error)

        return jsonify({
            "message": "Unable to update booking"
        }), 500

    finally:
        cursor.close()
        connection.close()


# DELETE USER BOOKING
@app.route("/user/bookings/<int:booking_id>", methods=["DELETE"])
@user_required
def delete_user_booking(booking_id):

    user_id = session.get("user_id")

    connection = get_db_connection()

    if connection is None:
        return jsonify({
            "message": "Database connection failed"
        }), 500

    cursor = connection.cursor()

    try:
        cursor.execute("""
            DELETE FROM bookings
            WHERE booking_id = %s AND user_id = %s
        """, (booking_id, user_id))

        if cursor.rowcount == 0:
            return jsonify({
                "status": "error",
                "message": "Booking not found"
            }), 404

        connection.commit()

        return jsonify({
            "status": "success",
            "message": "Booking deleted successfully"
        }), 200

    except Exception as error:
        connection.rollback()
        print("Delete Booking Error:", error)

        return jsonify({
            "message": "Unable to delete booking"
        }), 500

    finally:
        cursor.close()
        connection.close()


@app.route("/auth/logout", methods=["POST"])
def logout():

    session.clear()

    return jsonify({
        "message": "Logout successful"
    }), 200

@app.route("/admin/bookings", methods=["GET"])
@admin_required
def get_all_bookings():

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    query = """
        SELECT
            b.booking_id,
            b.user_id,
            b.room_id,
            u.username,
            u.email,
            r.property_name,
            r.location,
            b.check_in,
            b.check_out,
            b.guests,
            b.total_price,
            b.status
        FROM bookings b
        JOIN users u ON b.user_id = u.user_id
        JOIN rooms r ON b.room_id = r.room_id
        ORDER BY b.booking_id DESC
    """

    cursor.execute(query)
    bookings = cursor.fetchall()

    cursor.close()
    connection.close()

    return jsonify(bookings), 200

@app.route("/admin/bookings/<int:booking_id>", methods=["PUT"])
@admin_required
def update_booking_status(booking_id):

    data = request.get_json()
    status = data.get("status")

    if status not in ["Pending", "Confirmed", "Cancelled"]:
        return jsonify({"message": "Invalid booking status"}), 400

    connection = get_db_connection()
    cursor = connection.cursor()

    query = """
        UPDATE bookings
        SET status = %s
        WHERE booking_id = %s
    """

    cursor.execute(query, (status, booking_id))
    connection.commit()

    if cursor.rowcount == 0:
        cursor.close()
        connection.close()
        return jsonify({"message": "Booking not found"}), 404

    cursor.close()
    connection.close()

    return jsonify({"message": "Booking status updated successfully"}), 200

@app.route("/admin/bookings/<int:booking_id>", methods=["DELETE"])
@admin_required
def delete_booking(booking_id):

    connection = get_db_connection()
    cursor = connection.cursor()

    query = "DELETE FROM bookings WHERE booking_id = %s"

    cursor.execute(query, (booking_id,))
    connection.commit()

    if cursor.rowcount == 0:
        cursor.close()
        connection.close()
        return jsonify({"message": "Booking not found"}), 404

    cursor.close()
    connection.close()

    return jsonify({"message": "Booking deleted successfully"}), 200
@app.route("/admin/users", methods=["GET"])
@admin_required
def get_all_users():

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    query = """
        SELECT user_id, username, email
        FROM users
        ORDER BY user_id DESC
    """

    cursor.execute(query)
    users = cursor.fetchall()

    cursor.close()
    connection.close()

    return jsonify(users), 200
@app.route("/admin/users/<int:user_id>", methods=["PUT"])
@admin_required
def update_user(user_id):

    data = request.get_json()

    username = data.get("username")
    email = data.get("email")

    if not username or not email:
        return jsonify({"message": "All fields are required"}), 400

    connection = get_db_connection()
    cursor = connection.cursor()

    query = """
        UPDATE users
        SET username = %s, email = %s
        WHERE user_id = %s
    """

    try:
        cursor.execute(query, (username, email, user_id))
        connection.commit()

        if cursor.rowcount == 0:
            return jsonify({"message": "User not found"}), 404

        return jsonify({"message": "User updated successfully"}), 200

    except mysql.connector.IntegrityError:
        return jsonify({"message": "Email already exists"}), 409

    finally:
        cursor.close()
        connection.close()

@app.route("/admin/users/<int:user_id>", methods=["DELETE"])
@admin_required
def delete_user(user_id):

    connection = get_db_connection()
    cursor = connection.cursor()

    cursor.execute(
        "SELECT user_id FROM users WHERE user_id = %s",
        (user_id,)
    )

    user = cursor.fetchone()

    if not user:
        cursor.close()
        connection.close()
        return jsonify({"message": "User not found"}), 404

    cursor.execute(
        "SELECT booking_id FROM bookings WHERE user_id = %s LIMIT 1",
        (user_id,)
    )

    booking = cursor.fetchone()

    if booking:
        cursor.close()
        connection.close()
        return jsonify({
            "message": "Cannot delete user because bookings exist"
        }), 409

    cursor.execute(
        "DELETE FROM users WHERE user_id = %s",
        (user_id,)
    )

    connection.commit()

    cursor.close()
    connection.close()

    return jsonify({"message": "User deleted successfully"}), 200


# GET ALL ROOMS (USER)
@app.route("/user/rooms", methods=["GET"])
def get_user_rooms():

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    try:
        query = """
            SELECT
                room_id,
                property_name,
                image_url,
                location,
                property_type,
                description,
                price_per_night
            FROM rooms
            ORDER BY room_id DESC
        """

        cursor.execute(query)
        rooms = cursor.fetchall()

        return jsonify(rooms), 200

    except Exception as e:
        return jsonify({"message": str(e)}), 500

    finally:
        cursor.close()
        db.close()


if __name__ == "__main__":
    app.run(debug=True, port=5000)