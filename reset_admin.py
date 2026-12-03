

from getpass import getpass
from server import app, db, Admin
from werkzeug.security import generate_password_hash

email = "preethamkr137@gmail.com"

password = input("Enter your new admin password (visible): ")

if len(password) < 12:
    print("Password must contain at least 12 characters.")
else:
    with app.app_context():
        admin = Admin.query.filter_by(email=email).first()
        if admin:
            admin.password_hash = generate_password_hash(password)
            db.session.commit()
            print("Admin password updated successfully!")
