from app import app, db, bcrypt
from app import User

def create_admin():
    with app.app_context():
        admin_email = 'niveditamukri@gmail.com'
        admin_password = 'AdminPassword@123'
        admin_name = 'Admin'
        admin_address = 'Admin Office, HQ'  # You can change this value

        # Check if admin user already exists
        existing_admin = User.query.filter_by(email=admin_email).first()
        if existing_admin:
            print("Admin user already exists.")
            return

        # Create admin user with new schema fields
        hashed_pw = bcrypt.generate_password_hash(admin_password).decode('utf-8')
        admin_user = User(Name=admin_name, address=admin_address, email=admin_email, password=hashed_pw, role='Admin')

        db.session.add(admin_user)
        db.session.commit()
        print(f"Admin user created with email: {admin_email}\nPassword: {admin_password}")

if __name__ == "__main__":
    create_admin()
