from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, send_file
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from datetime import datetime
import io
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from sqlalchemy import func


app = Flask(__name__)
app.config['SECRET_KEY'] = 'your_secret_key_here_change_this'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///donation_tracker.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
migrate = Migrate(app, db)     # <-- Initialize migrate AFTER db

bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

def upgrade():
    with op.batch_alter_table('campaign', schema=None) as batch_op:
        batch_op.add_column(sa.Column('purpose', sa.String(length=255), nullable=False, server_default='Not specified'))
        batch_op.add_column(sa.Column('target_amount', sa.Float(), nullable=False, server_default='0'))

    # Optional: Remove server defaults after data populated
    with op.batch_alter_table('campaign', schema=None) as batch_op:
        batch_op.alter_column('purpose', server_default=None)
        batch_op.alter_column('target_amount', server_default=None)



# Models

class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    Name = db.Column(db.String(100))
    address = db.Column(db.String(200))
    email = db.Column(db.String(120), unique=True)
    password = db.Column(db.String(60))
    role = db.Column(db.String(20))
    verified = db.Column(db.Boolean, default=False)
    ngos = db.relationship('NGO', back_populates='user', lazy=True)
    donations = db.relationship('Donation', back_populates='donor', lazy=True)
    
class NGO(db.Model):
    __tablename__ = 'ngo'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    name = db.Column(db.String(200))
    registration_number = db.Column(db.String(100))
    year_established = db.Column(db.Integer)
    state = db.Column(db.String(100))
    description = db.Column(db.Text)
    office_address = db.Column(db.String(200))
    city = db.Column(db.String(100))
    pincode = db.Column(db.String(20))
    phone = db.Column(db.String(20))
    website = db.Column(db.String(200))
    bank_name = db.Column(db.String(100))
    account_number = db.Column(db.String(100))
    ifsc_code = db.Column(db.String(20))
    branch_name = db.Column(db.String(100))
    verified = db.Column(db.Boolean, default=False)
    user = db.relationship('User', back_populates='ngos')
    donations = db.relationship('Donation', back_populates='ngo', lazy=True)
    campaigns = db.relationship('Campaign', back_populates='ngo', lazy=True)
    is_blocked = db.Column(db.Boolean, default=False)

class Campaign(db.Model):
    __tablename__ = 'campaign'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=True)
    purpose = db.Column(db.String(255), nullable=False)
    target_amount = db.Column(db.Float, nullable=False)
    start_date = db.Column(db.DateTime, default=datetime.utcnow)
    end_date = db.Column(db.DateTime, nullable=False)
    ngo_id = db.Column(db.Integer, db.ForeignKey('ngo.id'), nullable=False)
    ngo = db.relationship('NGO', back_populates='campaigns')
    status = db.Column(db.String(20), nullable=False, default='Active')  # Add this line
    image = db.Column(db.String(256), nullable=True)  # Add this line

    def __repr__(self):
        return f'<Campaign {self.name} Goal: {self.target_amount}>'


class Donation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    amount = db.Column(db.Float, nullable=True)
    donor_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    ngo_id = db.Column(db.Integer, db.ForeignKey('ngo.id'), nullable=False)
    campaign_id = db.Column(db.Integer, db.ForeignKey('campaign.id'), nullable=True)
    date = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(20), default='Completed')
    payment_method = db.Column(db.String(50), default='Online')
    donation_type = db.Column(db.String(50), default='Money')
    message = db.Column(db.Text)
    donor = db.relationship('User', back_populates='donations')
    ngo = db.relationship('NGO', back_populates='donations')
    cause = db.Column(db.String(100), nullable=True)
    action_status = db.Column(db.String(20), default='Pending')  # New field


class DonationRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    ngo_name = db.Column(db.String(150), nullable=False)
    purpose = db.Column(db.String(200), nullable=False)
    quantity = db.Column(db.String(50))
    description = db.Column(db.Text)
    status = db.Column(db.String(50), default='Pending')
    donor_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    donor = db.relationship('User')  # assuming User is your user model with donor details
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Routes

@app.route('/')
def home():
   return render_template("home.html", current_year=datetime.now().year)

# Registration Route
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        Name = request.form.get('Name')
        Address = request.form.get('Address')
        email = request.form.get('email')
        password = request.form.get('password')
        role = 'Donor'  # Fixed to 'Donor' since this route is for donors

        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            flash("Email already registered. Please login.", "danger")
            return redirect(url_for('login', role='Donor'))

        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
        new_user = User(Name=Name, address=Address, email=email, password=hashed_password, role=role)

        db.session.add(new_user)
        db.session.commit()

        flash("Registration successful! Please login.", "success")
        return redirect(url_for('login', role='Donor'))

    return render_template('register.html')

# NGO registration route (simplified, expand as needed)
@app.route('/register_ngo', methods=['GET', 'POST'])
def register_ngo():
    if request.method == 'POST':
        ngo_name = request.form.get('ngo_name')
        address = request.form.get('address')
        email = request.form.get('email')
        password = request.form.get('password')

        # Check if email already registered
        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            flash('Email already registered. Please login.', 'danger')
            return redirect(url_for('login'))

        # Hash the password
        if not password:
            flash("Password cannot be empty.", "danger")
            return redirect(url_for('register_ngo'))
        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')

        # Create user with role NGO
        new_user = User(Name=ngo_name, address=address, email=email, password=hashed_password, role='NGO')
        db.session.add(new_user)
        db.session.commit()

        # Auto-login user after registration
        login_user(new_user)
        flash('Registration successful! Please complete your NGO profile.', 'success')
        return redirect(url_for('ngo_dashboard'))  # redirect to NGO profile completion page

    return render_template('register_ngo.html')




#----------------login------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    selected_role = request.args.get('role', '')

    if request.method == 'POST':
        # Ensure role is captured from form POST (for resubmissions)
        if not selected_role:
            selected_role = request.form.get('role', '')

        email = request.form.get('email')
        password = request.form.get('password')

        user = User.query.filter_by(email=email).first()

        if user and bcrypt.check_password_hash(user.password, password):
            login_user(user)
            flash(f'Welcome {user.Name}!', 'success')

            if user.role == 'Admin':
                return redirect(url_for('admin_dashboard'))

            elif user.role == 'NGO':
                ngo = NGO.query.filter_by(user_id=user.id).first()
                if ngo is None or not ngo.verified:
                    return redirect(url_for('ngo_profile'))
                else:
                    return redirect(url_for('ngo_dashboard'))

            elif user.role == 'Donor':
                return redirect(url_for('donor_dashboard'))

            # fallback
            return redirect(url_for('home'))

        else:
            flash('Login failed. Check your email and password.', 'danger')
            return render_template('login.html', selected_role=selected_role)

    # GET: Always pass selected_role for nav links or direct login access
    return render_template('login.html', selected_role=selected_role)

# Logout
@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('home'))

# ==========================================
# DASHBOARD ROUTES
# ==========================================

# Admin Dashboard
from flask import render_template, redirect, url_for, flash
from flask_login import login_required, current_user
from sqlalchemy import func
from datetime import datetime, timedelta

@app.route('/admin_dashboard')
@login_required
def admin_dashboard():
    if current_user.role != 'Admin':
        flash("Access denied.", "danger")
        return redirect(url_for('home'))
    
    # 1. Total Donors
    total_donors = User.query.filter_by(role='Donor').count()
    
    # 2. Total NGOs
    total_ngos = NGO.query.count()
    
    # 3. Total Donation Amount
    total_donation_amount = db.session.query(func.sum(Donation.amount)).filter(
        Donation.status == 'Completed'
    ).scalar() or 0
    
    # 4. Active Campaigns
    active_campaigns = Campaign.query.filter(
        Campaign.end_date >= datetime.utcnow()
    ).count()
    
    # 5. Recent Transactions (last 10)
    recent_transactions = db.session.query(
        Donation.amount,
        Donation.date,
        User.Name.label('donor_name'),
        NGO.name.label('ngo_name'),
        Campaign.name.label('campaign_name')
    ).outerjoin(User, Donation.donor_id == User.id)\
     .outerjoin(NGO, Donation.ngo_id == NGO.id)\
     .outerjoin(Campaign, Donation.campaign_id == Campaign.id)\
     .filter(Donation.status == 'Completed')\
     .order_by(Donation.date.desc())\
     .limit(4).all()
    
    # 6. Monthly Donation Data for Chart (last 12 months)
    donation_labels = []
    donation_amounts = []
    
    for i in range(11, -1, -1):
        month_date = datetime.utcnow() - timedelta(days=30*i)
        month_name = month_date.strftime('%b %Y')
        donation_labels.append(month_name)
        
        # Get donations for this month
        start_of_month = month_date.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        if i == 0:
            end_of_month = datetime.utcnow()
        else:
            next_month = month_date.replace(day=28) + timedelta(days=4)
            end_of_month = next_month.replace(day=1) - timedelta(seconds=1)
        
        month_total = db.session.query(func.sum(Donation.amount)).filter(
            Donation.date >= start_of_month,
            Donation.date <= end_of_month,
            Donation.status == 'Completed'
        ).scalar() or 0
        
        donation_amounts.append(int(month_total))
    
    current_year = datetime.utcnow().year
    
    return render_template(
        'admin_dashboard.html',
        total_donors=total_donors,
        total_ngos=total_ngos,
        total_donation_amount=int(total_donation_amount),
        active_campaigns=active_campaigns,
        recent_transactions=recent_transactions,
        donation_labels=donation_labels,
        donation_amounts=donation_amounts,
        current_year=current_year
    )




@app.route('/admin/donor_details', methods=['GET', 'POST'])
@login_required
def admin_donor_details():
    # Optional: uncomment role-based access control if needed
    # if current_user.role != 'Admin':
    #     flash("Access denied.", "danger")
    #     return redirect(url_for('home'))

    if request.method == 'POST':
        donor_id = request.form.get('donor_id')
        action = request.form.get('action')  # Expected values: 'block' or 'unblock'

        donor = User.query.filter_by(id=donor_id, role='Donor').first()
        if donor:
            if action == 'block':
                donor.verified = False  # Adjust if you use another field for block status
            elif action == 'unblock':
                donor.verified = True
            db.session.commit()
            flash(f"Donor {donor.Name} has been {'blocked' if action == 'block' else 'unblocked'} successfully.", "success")
        else:
            flash("Donor not found.", "danger")

        return redirect(url_for('admin_donor_details'))

    # For GET request, fetch all donors
    donors = User.query.filter_by(role='Donor').all()
    return render_template('admin_donor_details.html', donors=donors)


@app.route('/admin/ngo_details', methods=['GET', 'POST'])
@login_required
def admin_ngo_details():
    if current_user.role != 'Admin':
        flash("Access denied.", "danger")
        return redirect(url_for('home'))

    if request.method == 'POST':
        ngo_id = request.form.get('ngo_id')
        action = request.form.get('action')  # "approve", "reject", "activate", "deactivate"

        ngo = NGO.query.get(ngo_id)
        if not ngo:
            flash("NGO not found.", "danger")
            return redirect(url_for('admin_ngo_details'))

        user = User.query.get(ngo.user_id)
        if action == "approve":
            ngo.verified = True
            user.verified = True
            flash(f"NGO '{ngo.name}' approved successfully.", "success")
        elif action == "reject":
            ngo.verified = False
            ngo.rejected = True  # if you track rejected flag
            flash(f"NGO '{ngo.name}' rejected.", "info")
        elif action == "activate":
            ngo.verified = True
            user.verified = True
            flash(f"NGO '{ngo.name}' activated.", "success")
        elif action == "deactivate":
            ngo.verified = False
            user.verified = False
            flash(f"NGO '{ngo.name}' deactivated.", "warning")
        else:
            flash("Invalid action.", "danger")

        db.session.commit()
        return redirect(url_for('admin_ngo_details'))

    ngos = NGO.query.all()
    return render_template('admin_ngo_details.html', ngos=ngos)

from sqlalchemy import literal, text

@app.route('/admin/transactions')
@login_required
def admin_transactions():
    if current_user.role != 'Admin':
        flash('Access denied!', 'danger')
        return redirect(url_for('home'))

    donations = db.session.query(
        Donation.id.label('txn_id'),
        User.Name.label('donor_name'),
        NGO.name.label('ngo_name'),
        literal('Donation').label('donation_type'),
        Donation.status.label('status'),
        Donation.amount.label('amount'),
        literal('').label('cause'),
        Donation.date.label('txn_date'),
        literal('show_receipt').label('receipt'),
    ).join(User, Donation.donor_id == User.id)\
     .join(NGO, Donation.ngo_id == NGO.id)

    requests = db.session.query(
        DonationRequest.id.label('txn_id'),
        User.Name.label('donor_name'),
        DonationRequest.ngo_name.label('ngo_name'),
        literal('Request').label('donation_type'),
        DonationRequest.status.label('status'),
        literal('').label('amount'),
        DonationRequest.purpose.label('cause'),
        DonationRequest.created_at.label('txn_date'),
        literal('').label('receipt'),
    ).join(User, DonationRequest.donor_id == User.id)

    transactions = donations.union_all(requests).order_by(text('txn_date desc')).all()
    return render_template('admin_transactions.html', transactions=transactions)



from sqlalchemy import func

@app.route('/admin/campaigns')
@login_required
def admin_campaigns():
    if current_user.role != 'Admin':
        flash('Access denied!', 'danger')
        return redirect(url_for('home'))

    # Get all campaigns
    campaigns = Campaign.query.all()
    now = datetime.utcnow()

    # Calculate amount_collected for each campaign to avoid template errors
    for campaign in campaigns:
        total_collected = db.session.query(func.sum(Donation.amount)).filter(Donation.campaign_id == campaign.id).scalar()
        campaign.amount_collected = total_collected or 0

    return render_template('admin_campaigns.html', campaigns=campaigns, now=now)

@app.route('/admin/campaigns/toggle/<int:campaign_id>', methods=['POST'])
@login_required
def toggle_campaign_status(campaign_id):
    if current_user.role != 'Admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('home'))

    campaign = Campaign.query.get_or_404(campaign_id)

    if campaign.status == 'Active':
        campaign.status = 'Blocked'
        flash(f"Campaign '{campaign.name}' blocked.", 'success')
    else:
        campaign.status = 'Active'
        flash(f"Campaign '{campaign.name}' unblocked.", 'success')

    db.session.commit()
    return redirect(url_for('admin_campaigns'))


# @app.route('/admin/campaigns/toggle/<int:campaign_id>', methods=['POST'])
# @login_required
# def toggle_campaign_status(campaign_id):
#     if current_user.role != 'Admin':
#         flash('Access denied.', 'danger')
#         return redirect(url_for('home'))

#     campaign = Campaign.query.get_or_404(campaign_id)

#     if campaign.status == 'Active':
#         campaign.status = 'Blocked'
#         flash(f"Campaign '{campaign.name}' blocked.", 'success')
#     else:
#         campaign.status = 'Active'
#         flash(f"Campaign '{campaign.name}' unblocked.", 'success')

#     db.session.commit()
#     return redirect(url_for('admin_campaigns'))


@app.route('/admin/donations_daily')
@login_required
def donations_daily():
    if current_user.role != 'Admin':
        flash('Access denied!', 'danger')
        return redirect(url_for('home'))

    # Aggregate donations count or sum amount grouped by date
    daily_data = db.session.query(
        func.strftime('%Y-%m-%d', Donation.date).label('donation_date'),
        func.count(Donation.id).label('donation_count'),
        func.sum(Donation.amount).label('donation_amount')
    ).group_by('donation_date').order_by('donation_date').all()

    # Prepare data lists for chart.js
    dates = [row.donation_date for row in daily_data]
    counts = [row.donation_count for row in daily_data]
    amounts = [float(row.donation_amount) if row.donation_amount else 0 for row in daily_data]

    return render_template('admin_donations_daily.html', dates=dates, counts=counts, amounts=amounts)



# NGO Dashboard

@app.route('/ngo_dashboard')
@login_required
def ngo_dashboard():
    if current_user.role != 'NGO':
        flash("Access denied.", "danger")
        return redirect(url_for('home'))

    ngo_profile = NGO.query.filter_by(user_id=current_user.id).first()

    # Show reminder if profile missing or unverified
    if not ngo_profile or not ngo_profile.verified:
        approval_message = "Please complete your NGO profile and submit for admin approval."
        return render_template('ngo_dashboard.html', profile=ngo_profile, approval_message=approval_message)

    # Fetch ongoing active campaigns for this NGO (REMOVED is_blocked filter)
    ongoing_campaigns = Campaign.query.filter(
        Campaign.ngo_id == ngo_profile.id,
        Campaign.end_date >= datetime.utcnow()
    ).all()

    active_campaign_count = len(ongoing_campaigns)

    # Calculate the total donations received by this NGO
    total_donations = (
        db.session.query(func.sum(Donation.amount))
        .filter(Donation.ngo_id == ngo_profile.id, Donation.status == 'Completed')
        .scalar() or 0
    )

    # Load donation requests for this NGO (use model field accordingly)
    requests = DonationRequest.query.filter_by(ngo_name=ngo_profile.name).all()

    # Example: Replace with actual logic for volunteers if you have a model for it
    volunteer_count = 25

    return render_template(
        'ngo_dashboard.html',
        profile=ngo_profile,
        approval_message=None,
        requests=requests,
        ongoing_campaigns=ongoing_campaigns,
        active_campaign_count=active_campaign_count,
        total_donations=total_donations,
        volunteer_count=volunteer_count
    )



@app.route('/ngo_profile', methods=['GET', 'POST'])
@login_required
def ngo_profile():
    if current_user.role != 'NGO':
        flash("Access denied.", "danger")
        return redirect(url_for('home'))

    # Fetch existing profile or create new
    ngo_profile = NGO.query.filter_by(user_id=current_user.id).first()

    if request.method == 'POST':
        if not ngo_profile:
            ngo_profile = NGO(user_id=current_user.id)
            db.session.add(ngo_profile)

        # Update profile fields from form
        ngo_profile.name = request.form.get('name')
        ngo_profile.registration_number = request.form.get('registration_number')
        ngo_profile.year_established = request.form.get('year_established')
        ngo_profile.state = request.form.get('state')
        ngo_profile.description = request.form.get('description')
        ngo_profile.office_address = request.form.get('office_address')
        ngo_profile.city = request.form.get('city')
        ngo_profile.pincode = request.form.get('pincode')
        ngo_profile.phone = request.form.get('phone')
        ngo_profile.website = request.form.get('website')
        ngo_profile.bank_name = request.form.get('bank_name')
        ngo_profile.account_number = request.form.get('account_number')
        ngo_profile.ifsc_code = request.form.get('ifsc_code')
        ngo_profile.branch_name = request.form.get('branch_name')

        # Reset verification for admin re-approval
        ngo_profile.verified = False

        db.session.commit()  # Commit before redirecting!

        flash("Profile submitted. Awaiting admin approval.", "success")
        return redirect(url_for('ngo_dashboard'))

    # GET request
    return render_template('ngo_profile.html', profile=ngo_profile)

# List donation requests for an NGO


@app.route('/ngo/request_donation')
@login_required
def request_donation():
    if current_user.role != 'NGO':
        flash("Access denied.", "danger")
        return redirect(url_for('home'))

    # Fetch the NGO corresponding to the logged-in user
    ngo = NGO.query.filter_by(user_id=current_user.id).first()
    if not ngo:
        flash("Please complete your NGO profile first.", "warning")
        return redirect(url_for('ngo_profile'))

    # Fetch all donation requests related to this NGO
    # Make sure DonationRequest model includes donor_name field to be accessible here
    requests = DonationRequest.query.filter_by(ngo_name=ngo.name).all()

    # Pass the fetched requests (including donor_name) to the template
    return render_template('request_donation.html', requests=requests)


@app.route('/ngo/request_donation/new', methods=['GET', 'POST'])
@login_required
def new_request_donation():
    if current_user.role != 'NGO':
        flash("Access denied.", "danger")
        return redirect(url_for('home'))

    ngo = NGO.query.filter_by(user_id=current_user.id).first()
    if not ngo:
        flash("Please complete your NGO profile first.", "warning")
        return redirect(url_for('ngo_profile'))

    donors = User.query.filter_by(role='Donor').all()
    if request.method == 'POST':
        purpose = request.form.get('purpose')
        quantity = request.form.get('quantity')
        description = request.form.get('description')
        donor_id = request.form.get('donor_id')
        donation_request = DonationRequest(
            ngo_name=ngo.name,
            purpose=purpose,
            quantity=quantity,
            description=description,
            donor_id=donor_id,
            status='Pending'
        )
        db.session.add(donation_request)
        db.session.commit()
        flash("Donation request sent successfully.", "success")
        return redirect(url_for('request_donation'))
    return render_template('new_request_donation.html', donors=donors)

      


@app.route('/ngo/received-donations')
@login_required
def ngo_received_donations():
    if current_user.role != 'NGO':
        flash('Access denied!', 'danger')
        return redirect(url_for('home'))

    ngo = NGO.query.filter_by(user_id=current_user.id).first()
    if not ngo:
        flash('NGO profile not found!', 'warning')
        return redirect(url_for('home'))

    # Fetch all received donations (filter by completed, if desired)
    donations = Donation.query.filter_by(ngo_id=ngo.id, status='Completed').all()

    # Calculate total received
    total_received = db.session.query(func.sum(Donation.amount)).filter(
        Donation.ngo_id == ngo.id,
        Donation.status == 'Completed'
    ).scalar() or 0

    return render_template(
        'received_donations.html',
        donations=donations,
        total_received=total_received
    )



# @app.route('/ngo/campaigns', endpoint='ngo_campaigns_view')
# @login_required
# def ngo_campaigns():
#     if current_user.role != 'NGO':  # access control
#         flash('Access Denied!', 'danger')
#         return redirect(url_for('home'))

#     ngo = NGO.query.filter_by(user_id=current_user.id).first()
#     if not ngo:
#         flash('Complete your NGO profile first.', 'warning')
#         return redirect(url_for('ngo_profile'))

#     campaigns = Campaign.query.filter_by(ngo_id=ngo.id).all()
#     return render_template('ngo_campaigns.html', campaigns=campaigns)

from sqlalchemy import literal, text

from sqlalchemy import literal, text, func

@app.route('/ngo/transactions')
@login_required
def ngo_transactions():
    if current_user.role != 'NGO':
        flash('Access denied!', 'danger')
        return redirect(url_for('home'))

    ngo = NGO.query.filter_by(user_id=current_user.id).first()
    if not ngo:
        flash('NGO profile not found!', 'warning')
        return redirect(url_for('home'))

    ngo_name = ngo.name

    # Get all donations for this NGO
    donations = db.session.query(
        Donation.id,
        Donation.date.label('txn_date'),
        Donation.amount,
        Donation.status,
        Donation.donor_id,
        User.Name.label('donor_name'),
        literal('Donation').label('type'),
        literal(None).label('request_status'),
        literal(None).label('purpose')
    ).join(User, Donation.donor_id == User.id)\
     .filter(Donation.ngo_id == ngo.id)

    # Calculate total received donations (Completed only)
    total_received = db.session.query(func.sum(Donation.amount)).filter(
        Donation.ngo_id == ngo.id,
        Donation.status == 'Completed'
    ).scalar() or 0

    # Get donation requests for this NGO
    requests = db.session.query(
        DonationRequest.id,
        DonationRequest.created_at.label('txn_date'),
        literal(None).label('amount'),
        literal(None).label('status'),
        DonationRequest.donor_id,
        User.Name.label('donor_name'),
        literal('Request').label('type'),
        DonationRequest.status.label('request_status'),
        DonationRequest.purpose
    ).join(User, DonationRequest.donor_id == User.id)\
     .filter(DonationRequest.ngo_name == ngo_name)

    # Combine and order all transactions
    transactions = donations.union_all(requests).order_by(text('txn_date desc')).all()

    return render_template(
        'ngo_transactions.html',
        transactions=transactions,
        total_received=total_received
    )



# Donor Dashboard
@app.route('/donor/dashboard')
@login_required
def donor_dashboard():
    from sqlalchemy import func, extract
    from datetime import datetime
    
    # Check user role
    if current_user.role != 'Donor':
        flash('Access denied!', 'danger')
        return redirect(url_for('home'))
    
    # Total amount donated
    total_donated = db.session.query(func.sum(Donation.amount))\
        .filter_by(donor_id=current_user.id).scalar() or 0
    
    # Completed campaigns count (campaigns donor supported that are now completed)
    completed_campaigns = db.session.query(Campaign.id)\
        .join(Donation, Donation.campaign_id == Campaign.id)\
        .filter(Donation.donor_id == current_user.id)\
        .filter(Campaign.status == 'Completed')\
        .distinct().count()
    
    # Donations this month
    donations_this_month = Donation.query.filter(
        Donation.donor_id == current_user.id,
        extract('month', Donation.date) == datetime.now().month,
        extract('year', Donation.date) == datetime.now().year
    ).count()
    
    # Unique NGOs supported by this donor
    supported_ngos = db.session.query(NGO.id)\
        .join(Campaign, Campaign.ngo_id == NGO.id)\
        .join(Donation, Donation.campaign_id == Campaign.id)\
        .filter(Donation.donor_id == current_user.id)\
        .distinct().count()
    
    # Ongoing/Active campaigns with progress calculation
    active_campaigns_query = Campaign.query.filter_by(status='Active').all()
    
    ongoing_campaigns_list = []
    for camp in active_campaigns_query:
        # Calculate raised amount from donations for this campaign
        raised = db.session.query(func.sum(Donation.amount))\
            .filter_by(campaign_id=camp.id).scalar() or 0
        
        # Calculate progress percentage
        progress_percent = round((raised / camp.target_amount * 100), 1) if camp.target_amount > 0 else 0
        
        # Create campaign object for template
        campaign_data = type('obj', (object,), {
            'id': camp.id,
            'name': camp.name,
            'ngo_name': camp.ngo.name if camp.ngo else 'N/A',
            'end_date': camp.end_date,
            'goal_amount': camp.target_amount,
            'raised_amount': raised,
            'progress_percent': min(progress_percent, 100),  # Cap at 100%
            'status': camp.status,
            'image': camp.image or 'default.png',
            'purpose': camp.purpose if hasattr(camp, 'purpose') else '',
            'description': camp.description if hasattr(camp, 'description') else ''
        })()
        
        ongoing_campaigns_list.append(campaign_data)
    
    # Recent donations with campaign and NGO info
    recent = db.session.query(
        Donation,
        Campaign.name.label('campaign_name'),
        NGO.name.label('ngo_name'),
        Campaign.image.label('campaign_image')
    ).outerjoin(Campaign, Donation.campaign_id == Campaign.id)\
     .outerjoin(NGO, Campaign.ngo_id == NGO.id)\
     .filter(Donation.donor_id == current_user.id)\
     .order_by(Donation.date.desc())\
     .limit(4).all()
    
    recent_donations = []
    for row in recent:
        donation = row[0]
        campaign_name = row[1] or 'General Donation'
        ngo_name = row[2] or 'N/A'
        campaign_img = row[3] if row[3] else 'default.png'
        recent_donations.append((donation, campaign_name, ngo_name, campaign_img))
    
    # Badge system based on total donations
    total_donations = Donation.query.filter_by(donor_id=current_user.id).count()
    badge_count = total_donations // 2
    badges = [
        {"title": "Helper Novice", "is_earned": badge_count >= 1},
        {"title": "Caring Contributor", "is_earned": badge_count >= 2},
        {"title": "Generous Giver", "is_earned": badge_count >= 3},
        {"title": "Philanthropist", "is_earned": badge_count >= 4},
        {"title": "Hero of Humanity", "is_earned": badge_count >= 5},
        {"title": "Legendary Supporter", "is_earned": badge_count >= 6},
    ]
    
    return render_template(
        'donor_dashboard.html',
        current_user=current_user,
        total_donated=round(total_donated, 2),
        completed_campaigns=completed_campaigns,
        donations_this_month=donations_this_month,
        supported_ngos=supported_ngos,
        ongoing_campaigns_list=ongoing_campaigns_list,
        recent_donations=recent_donations,
        badges=badges
    )


# @app.route('/donor/dashboard')
# @login_required
# def donor_dashboard():
#     from sqlalchemy import func, extract
#     from datetime import datetime
    
#     # Check user role
#     if current_user.role != 'Donor':
#         flash('Access denied!', 'danger')
#         return redirect(url_for('home'))
    
#     # Total amount donated
#     total_donated = db.session.query(func.sum(Donation.amount))\
#         .filter_by(donor_id=current_user.id).scalar() or 0
    
#     # Total number of donations
#     total_donations = Donation.query.filter_by(donor_id=current_user.id).count()
    
#     # Recent donations with campaign and NGO info (with fallback image)
#     recent = db.session.query(
#         Donation,
#         Campaign.name.label('campaign_name'),
#         NGO.name.label('ngo_name'),
#         Campaign.image.label('campaign_image')
#     ).outerjoin(Campaign, Donation.campaign_id == Campaign.id)\
#      .outerjoin(NGO, Campaign.ngo_id == NGO.id)\
#      .filter(Donation.donor_id == current_user.id)\
#      .order_by(Donation.date.desc())\
#      .limit(5).all()
    
#     recent_donations = []
#     for row in recent:
#         donation = row[0]
#         campaign_name = row[1] or 'General Donation'
#         ngo_name = row[2] or 'N/A'
#         campaign_img = row[3] if row[3] else 'default.png'
#         recent_donations.append((donation, campaign_name, ngo_name, campaign_img))
    
#     # Active and completed campaigns
#     launched_campaigns = Campaign.query.filter(
#         Campaign.status.in_(['Active', 'Completed'])
#     ).order_by(Campaign.id.desc()).all()
    
#     ongoing_campaigns_list = [c for c in launched_campaigns if c.status == 'Active']
#     latest_campaign = launched_campaigns[0] if launched_campaigns else None
    
#     # Active campaigns count (campaigns donor has supported)
#     active_campaigns = db.session.query(Campaign.id)\
#         .join(Donation, Donation.campaign_id == Campaign.id)\
#         .filter(Donation.donor_id == current_user.id)\
#         .filter(Campaign.status == 'Active')\
#         .distinct().count()
    
#     # Badge system based on donation count
#     badge_count = len(recent_donations) // 2
#     badges = [
#         {"title": "Helper Novice", "is_earned": badge_count >= 1},
#         {"title": "Caring Contributor", "is_earned": badge_count >= 2},
#         {"title": "Generous Giver", "is_earned": badge_count >= 3},
#         {"title": "Philanthropist", "is_earned": badge_count >= 4},
#         {"title": "Hero of Humanity", "is_earned": badge_count >= 5},
#         {"title": "Legendary Supporter", "is_earned": badge_count >= 6},
#     ]
#     current_badge_index = min(badge_count, len(badges) - 1)
    
#     # Pending donation requests
#     donation_requests = DonationRequest.query.filter_by(status='Pending').all()
    
#     # Donations this month
#     donations_this_month = Donation.query.filter(
#         Donation.donor_id == current_user.id,
#         extract('month', Donation.date) == datetime.now().month,
#         extract('year', Donation.date) == datetime.now().year
#     ).count()
    
#     # Unique NGOs supported by this donor
#     supported_ngos_query = db.session.query(NGO.id)\
#         .join(Campaign, Campaign.ngo_id == NGO.id)\
#         .join(Donation, Donation.campaign_id == Campaign.id)\
#         .filter(Donation.donor_id == current_user.id)\
#         .distinct()
    
#     supported_ngos = supported_ngos_query.count()
    
#     return render_template(
#         'donor_dashboard.html',
#         donor=current_user,
#         total_donated=total_donated,
#         total_donations=total_donations,
#         recent_donations=recent_donations,
#         badges=badges,
#         current_badge_index=current_badge_index,
#         donation_requests=donation_requests,
#         launched_campaigns=launched_campaigns,
#         latest_campaign=latest_campaign,
#         ongoing_campaigns_list=ongoing_campaigns_list,
#         campaigns=ongoing_campaigns_list,  # Added for template compatibility
#         active_campaigns=active_campaigns,  # Added campaigns count
#         donations_this_month=donations_this_month,
#         ngos_supported=supported_ngos,
#         supported_ngos=supported_ngos
#     )




#--------Make donation---------------
@app.route('/donate', methods=['GET', 'POST'])
@login_required
def donate():
    if current_user.role != "Donor":
        flash("Only donors can make donations!", "warning")
        return redirect(url_for('home'))

    if request.method == 'POST':
        ngo_id = request.form.get('ngo_id', type=int)
        campaign_id = request.form.get('campaign_id', type=int)
        donation_cause = request.form.get('donation_cause')
        donation_type = request.form.get('donation_type')
        amount = request.form.get('amount', type=float)

        # Validate inputs
        if not ngo_id or amount is None or amount <= 0 or not donation_type or not donation_cause:
            flash("Please fill all required fields properly.", "danger")
            return redirect(url_for('donate'))  # Or provide better form feedback

        # Create donation with status 'Completed' immediately regardless of type
        donation = Donation(
            donor_id=current_user.id,
            ngo_id=ngo_id,
            campaign_id=campaign_id if campaign_id != 0 else None,
            cause=donation_cause,
            donation_type=donation_type,
            amount=amount,
            status='Completed',
            payment_method='Cash' if donation_type == 'Cash' else 'Online',
            action_status='Verified',
            date=datetime.utcnow(),
        )

        db.session.add(donation)
        db.session.commit()

        flash("Thank you for your donation!", "success")
        return redirect(url_for('donate'))

    # GET method fallback if someone tries GET on /donate POST handler
    ngos = NGO.query.filter_by(verified=True).all()
    campaigns = Campaign.query.filter(Campaign.end_date >= datetime.utcnow()).all()
    return render_template('donate.html', ngos=ngos, campaigns=campaigns)

# @app.route('/donor/active_campaigns', endpoint='ngo_campaigns_view)
# @login_required
# def active_campaigns():
#     if current_user.role != 'Donor':
#         flash('Access denied!', 'danger')
#         return redirect(url_for('home'))

#     # Fetch campaigns whose end_date is in the future
#     active_campaigns = Campaign.query.filter(Campaign.end_date >= datetime.utcnow()).all()
#     return render_template('active_campaigns.html', campaigns=active_campaigns)

@app.route('/donation_request', methods=['GET', 'POST'])
@login_required
def donation_request():
    if current_user.role != "Donor":
        flash("Only donors can view donation requests!", "warning")
        return redirect(url_for('home'))

    # Query donation requests with status Pending and assigned to current donor
    requests = DonationRequest.query.filter_by(status="Pending", donor_id=current_user.id).all()

    if request.method == "POST":
        req_id = request.form.get('request_id')
        action = request.form.get('action')

        donation_request = DonationRequest.query.get_or_404(req_id)

        # Verify that this request belongs to the logged-in donor
        if donation_request.donor_id != current_user.id:
            flash("Unauthorized action.", "danger")
            return redirect(url_for('donation_request'))

        if action == "approve":
            donation_request.status = "Approved"
            db.session.commit()
            flash(f"Donation request #{req_id} approved. Redirecting to donation page...", "success")
            return redirect(url_for('donate_request', request_id=req_id))
        elif action == "reject":
            donation_request.status = "Rejected"
            db.session.commit()
            flash(f"Donation request #{req_id} rejected.", "info")
            return redirect(url_for('donation_request'))
        else:
            flash("Invalid action.", "danger")
            return redirect(url_for('donation_request'))

    return render_template('donation_request.html', requests=requests)



@app.route('/donate/request/<int:request_id>', methods=['GET', 'POST'])
@login_required
def donate_request(request_id):
    if current_user.role != 'Donor':
        flash('Only donors can make donations.', 'danger')
        return redirect(url_for('home'))

    donation_req = DonationRequest.query.get_or_404(request_id)
    ngo = NGO.query.filter_by(name=donation_req.ngo_name).first()
    campaigns = Campaign.query.filter(Campaign.ngo_id == ngo.id, Campaign.end_date >= datetime.utcnow()).all() if ngo else []

    if request.method == 'POST':
        donation_type = request.form['donation_type']
        amount = float(request.form['amount'])

        donation = Donation(
            donor_id=current_user.id,
            ngo_id=ngo.id if ngo else None,
            campaign_id=None,
            cause=donation_req.purpose,
            donation_type=donation_type,
            amount=amount,
            status='Completed',
            payment_method='Cash' if donation_type == 'Cash' else 'Online',
            action_status='Verified',
            date=datetime.utcnow(),
        )
        db.session.add(donation)
        donation_req.status = 'Completed'
        db.session.commit()

        flash('Thank you for your donation!', 'success')
        return redirect(url_for('donor_dashboard'))

    return render_template(
        'donate_request.html',
        donation_request=donation_req,
        ngo=ngo,
        campaigns=campaigns
    )




@app.route('/track_donation')
@login_required
def track_donation():
    if current_user.role != 'Donor':
        flash('Access denied: Only donors can track donations.', 'danger')
        return redirect(url_for('home'))
    donations = Donation.query.filter_by(donor_id=current_user.id).order_by(Donation.date.desc()).all()
    return render_template('donation_history.html', donations=donations)


@app.route('/donor_transactions')
@login_required
def donor_transactions():
    if current_user.role != 'Donor':
        flash('Access denied!', 'danger')
        return redirect(url_for('home'))

    donations = db.session.query(
        Donation,
        Campaign.name.label('campaign_name'),
        NGO.name.label('ngo_name'),
    ).outerjoin(Campaign, Donation.campaign_id == Campaign.id
    ).outerjoin(NGO, Donation.ngo_id == NGO.id
    ).filter(Donation.donor_id == current_user.id
    ).order_by(Donation.date.desc()).all()

    # Fetch all donation request purposes for this donor
    request_purposes = {
        r.purpose for r in DonationRequest.query.all()
    }

    transactions = []
    total = 0
    for donation, campaign_name, ngo_name in donations:
        if donation.campaign_id and campaign_name:
            campaign_label = campaign_name
        elif donation.cause and donation.cause in request_purposes:
            campaign_label = 'Donation Request'
        else:
            campaign_label = 'General'

        transactions.append({
            'id': donation.id,
            'date': donation.date,
            'ngo_name': ngo_name,
            'campaign_label': campaign_label,
            'amount': donation.amount,
            'status': donation.status
        })
        if donation.amount:
            total += donation.amount

    return render_template(
        'donor_transactions.html',
        transactions=transactions,
        total=total
    )

@app.route('/donor/rewards')
@login_required
def donor_rewards():
    if current_user.role != 'Donor':
        flash('Access denied.', 'danger')
        return redirect(url_for('home'))

    donations = Donation.query.filter_by(donor_id=current_user.id).all()
    badge_count = len(donations) // 2

    badges = [
        {"icon": "🪙", "label": "Helper Novice",  "color": "#1aaf84", "earned": badge_count >= 1},
        {"icon": "🤝", "label": "Caring Contributor", "color": "#0697d8", "earned": badge_count >= 2},
        {"icon": "💙", "label": "Generous Giver", "color": "#fc770e", "earned": badge_count >= 3},
        {"icon": "🏆", "label": "Philanthropist", "color": "#b07dfb", "earned": badge_count >= 4},
        {"icon": "🦸", "label": "Hero of Humanity","color": "#ef4747", "earned": badge_count >= 5},
        {"icon": "👑", "label": "Legendary Supporter","color": "#ce9b1f", "earned": badge_count >= 6}
    ]

    current_badge_index = min(badge_count - 1, len(badges) - 1) if badge_count > 0 else -1

    return render_template('donor_rewards.html', badges=badges, current_badge_index=current_badge_index)

@app.route('/donation/history')
@login_required
def donation_history():
    donations = []
    if current_user.role == 'Donor':
        donations = Donation.query.filter_by(donor_id=current_user.id).order_by(Donation.date.desc()).all()
    elif current_user.role == 'NGO':
        ngo = NGO.query.filter_by(user_id=current_user.id).first()
        if ngo:
            donations = Donation.query.filter_by(ngo_id=ngo.id).order_by(Donation.date.desc()).all()
    elif current_user.role == 'Admin':
        donations = Donation.query.order_by(Donation.date.desc()).all()
    return render_template('donation_history.html', donations=donations)




#---------Download Receipt-------------
import io
from flask import send_file, flash, redirect, url_for
from flask_login import current_user, login_required
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter

@app.route('/donation/receipt/<int:donation_id>/animated')
@login_required
def animated_receipt(donation_id):
    donation = Donation.query.get_or_404(donation_id)

    # Permission check: admin, donor, or NGO user
    ngo_user_id = donation.ngo.user_id if donation.ngo else None
    if (current_user.role != 'Admin' and
        donation.donor_id != current_user.id and
        current_user.id != ngo_user_id):
        flash('Access denied!', 'danger')
        return redirect(url_for('home'))

    return render_template('animated_receipt.html', donation=donation)


import io
from flask import send_file, flash, redirect, url_for
from flask_login import current_user, login_required
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.pdfbase.pdfmetrics import stringWidth

@app.route('/donation/receipt/<int:donation_id>')
@login_required
def download_receipt(donation_id):
    donation = Donation.query.get_or_404(donation_id)

    ngo_user_id = donation.ngo.user_id if donation.ngo else None

    if (
        current_user.role != 'Admin' and
        donation.donor_id != current_user.id and
        current_user.id != ngo_user_id
    ):
        flash('Access denied!', 'danger')
        return redirect(url_for('home'))

    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=letter)
    page_width, page_height = letter

    def draw_centered_text(y, text, font_name="Helvetica", font_size=12):
        text_width = stringWidth(text, font_name, font_size)
        x = (page_width - text_width) / 2
        pdf.setFont(font_name, font_size)
        pdf.drawString(x, y, text)

    # Title
    draw_centered_text(750, "Donation Receipt", font_name="Helvetica-Bold", font_size=20)

    # Details with spacing between lines
    current_y = 700
    line_spacing = 20

    draw_centered_text(current_y, f"Receipt ID: #{donation.id}")
    current_y -= line_spacing
    draw_centered_text(current_y, f"Date: {donation.date.strftime('%d-%m-%Y %H:%M') if donation.date else 'N/A'}")
    current_y -= line_spacing
    draw_centered_text(current_y, f"Donor: {donation.donor.Name if donation.donor else 'N/A'}")
    current_y -= line_spacing
    draw_centered_text(current_y, f"NGO: {donation.ngo.name if donation.ngo else 'N/A'}")
    current_y -= line_spacing
    draw_centered_text(current_y, f"Amount: ₹{donation.amount if donation.amount else 'N/A'}")
    current_y -= line_spacing

    if hasattr(donation, 'payment_method'):
        draw_centered_text(current_y, f"Payment Method: {donation.payment_method}")
        current_y -= line_spacing

    draw_centered_text(current_y, f"Status: {donation.status}")
    current_y -= line_spacing

    if donation.message:
        draw_centered_text(current_y, f"Message: {donation.message}")
        current_y -= line_spacing

    current_y -= 30
    draw_centered_text(current_y, "Thank you for your generous donation!", font_name="Helvetica-Bold", font_size=14)

    pdf.save()
    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name=f'receipt_{donation.id}.pdf',
        mimetype='application/pdf'
    )


# ==========================================
# CAMPAIGN ROUTES
# ==========================================

# View All Campaigns
from sqlalchemy import func

@app.route('/ngo/campaigns')
@login_required
def ngo_campaigns():
    if current_user.role != 'NGO':
        flash("Access denied!", "danger")
        return redirect(url_for('home'))

    ngo = NGO.query.filter_by(user_id=current_user.id).first()
    if not ngo:
        flash("Please complete NGO profile first.", "warning")
        return redirect(url_for('ngo_profile'))

    # Query all campaigns of NGO
    campaigns = Campaign.query.filter_by(ngo_id=ngo.id).all()
    now = datetime.utcnow()

    # For each campaign, calculate amount_collected by summing donations.amount
    for campaign in campaigns:
        total_collected = db.session.query(func.sum(Donation.amount)).filter(Donation.campaign_id == campaign.id).scalar()
        campaign.amount_collected = total_collected or 0  # Attach dynamically

    return render_template('ngo_campaigns.html', campaigns=campaigns, now=now)




@app.route('/donor/active_campaigns')
@login_required
def donor_active_campaigns():
    if current_user.role != 'Donor':
        flash("Access denied!", "danger")
        return redirect(url_for('home'))

    campaigns = Campaign.query.filter(
        Campaign.end_date >= datetime.utcnow(),
        Campaign.status == 'Active'
    ).all()

    for campaign in campaigns:
        total_collected = db.session.query(func.sum(Donation.amount)) \
            .filter(Donation.campaign_id == campaign.id).scalar() or 0
        campaign.amount_collected = total_collected

    return render_template('donor_active_campaigns.html', campaigns=campaigns)

@app.route('/donate/campaign/<int:campaign_id>', methods=['GET', 'POST'])
@login_required
def donate_campaign(campaign_id):
    if current_user.role != 'Donor':
        flash('Only donors can donate.', 'danger')
        return redirect(url_for('home'))

    campaign = Campaign.query.get_or_404(campaign_id)
    ngo = NGO.query.get_or_404(campaign.ngo_id)

    if request.method == 'POST':
        donation_type = request.form.get('donation_type')
        amount = float(request.form.get('amount'))
        
        # Validate inputs, then:

        donation = Donation(
            donor_id=current_user.id,
            ngo_id=ngo.id,
            campaign_id=campaign.id,
            cause=campaign.purpose,
            donation_type=donation_type,
            amount=amount,
            status='Completed',
            payment_method='Cash' if donation_type == 'Cash' else 'Online',
            action_status='Verified',
            date=datetime.utcnow(),
        )
        db.session.add(donation)
        db.session.commit()

        flash('Thank you for your donation!', 'success')
        return redirect(url_for('donor_dashboard'))

    return render_template('donate_campaign.html', campaign=campaign, ngo=ngo)


# Create Campaign (NGO only)
@app.route('/create_campaign', methods=['GET', 'POST'])
@login_required
def create_campaign():
    if current_user.role != 'NGO':
        flash("Access denied.", "danger")
        return redirect(url_for('home'))
    
    ngo_profile = NGO.query.filter_by(user_id=current_user.id).first()
    
    if request.method == 'POST':
        name = request.form.get('name')
        purpose = request.form.get('purpose')
        target_amount = request.form.get('target_amount')
        start_date = request.form.get('start_date')
        end_date = request.form.get('end_date')
        
        # Create new campaign
        new_campaign = Campaign(
            name=name,
            purpose=purpose,
            target_amount=target_amount,
            start_date=datetime.strptime(start_date, '%Y-%m-%d'),
            end_date=datetime.strptime(end_date, '%Y-%m-%d'),
            ngo_id=ngo_profile.id
        )
        db.session.add(new_campaign)
        db.session.commit()
        
        # Flash success message
        flash('✅ Campaign created successfully! Check the Campaigns section.', 'success')
        return redirect(url_for('create_campaign'))
    
    return render_template('create_campaign.html', profile=ngo_profile)




if __name__ == "__main__":
    with app.app_context():
        db.create_all()  # Create tables if they don't exist
        app.run(debug=True)
