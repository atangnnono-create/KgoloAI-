from flask import Flask, request, jsonify, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity
from flask_cors import CORS
from cryptography.fernet import Fernet
import pandas as pd
import os
import io

app = Flask(__name__, static_folder='static', static_url_path='/static')
CORS(app)

# Config
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///kgoloai.db'
app.config['JWT_SECRET_KEY'] = os.environ.get("JWT_SECRET_KEY", "fallback-secret")
db = SQLAlchemy(app)
bcrypt = Bcrypt(app)
jwt = JWTManager(app)

# NOTE: Fernet.generate_key() creates a NEW key every restart if ENCRYPTION_KEY
# isn't set as an env var -- any previously encrypted records would become
# unreadable. Set ENCRYPTION_KEY as a persistent secret in your environment.
ENCRYPTION_KEY = os.environ.get("ENCRYPTION_KEY")
if not ENCRYPTION_KEY:
    ENCRYPTION_KEY = Fernet.generate_key()
    print("WARNING: No ENCRYPTION_KEY set. Generated a temporary one - "
          "set ENCRYPTION_KEY in your environment for persistent data.")
elif isinstance(ENCRYPTION_KEY, str):
    ENCRYPTION_KEY = ENCRYPTION_KEY.encode()

fernet = Fernet(ENCRYPTION_KEY)


# Models
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)


class Record(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    encrypted_data = db.Column(db.LargeBinary)


# --- Page routes ---
@app.route('/')
def index():
    return send_from_directory(app.static_folder, 'index.html')


@app.route('/dashboard')
def dashboard():
    return send_from_directory(app.static_folder, 'dashboard.html')


# --- PWA routes ---
@app.route('/service-worker.js')
def service_worker():
    # Served from the root path (not /static/) so its default scope covers
    # the whole app ('/'), letting it control both '/' and '/dashboard'.
    response = send_from_directory(app.static_folder, 'service-worker.js')
    response.headers['Service-Worker-Allowed'] = '/'
    response.headers['Cache-Control'] = 'no-cache'
    return response


@app.route('/static/manifest.json')
def manifest():
    return send_from_directory(app.static_folder, 'manifest.json', mimetype='application/manifest+json')


# --- API routes ---
@app.route('/register', methods=['POST'])
def register():
    data = request.json
    if not data or not data.get('username') or not data.get('password'):
        return jsonify({"msg": "Username and password required"}), 400

    if User.query.filter_by(username=data['username']).first():
        return jsonify({"msg": "Username already taken"}), 409

    hashed_pw = bcrypt.generate_password_hash(data['password']).decode('utf-8')
    new_user = User(username=data['username'], password=hashed_pw)
    db.session.add(new_user)
    db.session.commit()
    return jsonify({"msg": "User registered successfully"})


@app.route('/login', methods=['POST'])
def login():
    data = request.json
    user = User.query.filter_by(username=data.get('username')).first()
    if user and bcrypt.check_password_hash(user.password, data.get('password')):
        token = create_access_token(identity=str(user.id))
        return jsonify(access_token=token)
    return jsonify({"msg": "Invalid credentials"}), 401


@app.route('/upload', methods=['POST'])
@jwt_required()
def upload_file():
    user_id = get_jwt_identity()

    if 'file' not in request.files:
        return jsonify({"msg": "No file provided"}), 400

    file = request.files['file']
    try:
        df = pd.read_csv(file)
    except Exception:
        return jsonify({"msg": "Could not read file as CSV"}), 400

    required_cols = {'sales', 'expenses'}
    if not required_cols.issubset(df.columns):
        return jsonify({"msg": f"CSV must contain columns: {', '.join(required_cols)}"}), 400

    encrypted = fernet.encrypt(df.to_csv(index=False).encode())
    new_record = Record(user_id=user_id, encrypted_data=encrypted)
    db.session.add(new_record)
    db.session.commit()
    return jsonify({"msg": "Data securely stored"})


@app.route('/insights', methods=['GET'])
@jwt_required()
def insights():
    user_id = get_jwt_identity()
    record = Record.query.filter_by(user_id=user_id).order_by(Record.id.desc()).first()
    if not record:
        return jsonify({"msg": "No records found", "insights": []})

    decrypted = fernet.decrypt(record.encrypted_data).decode()
    df = pd.read_csv(io.StringIO(decrypted))

    insights_list = []
    total_sales = df['sales'].sum()
    total_expenses = df['expenses'].sum()
    profit = total_sales - total_expenses

    if profit > 0:
        insights_list.append(f"Business is profitable with net profit of {profit}.")
    else:
        insights_list.append(f"Business is running at a loss of {abs(profit)}.")

    if len(df) > 1:
        growth = df['sales'].iloc[-1] - df['sales'].iloc[0]
        if growth > 0:
            insights_list.append(f"Sales grew by {growth} since the first record.")
        else:
            insights_list.append(f"Sales declined by {abs(growth)} since the first record.")

    avg_expenses = df['expenses'].mean()
    latest_expense = df['expenses'].iloc[-1]
    if latest_expense > avg_expenses * 1.5:
        insights_list.append("Warning: Latest expenses are significantly above average.")

    if profit < 0 and latest_expense > avg_expenses:
        insights_list.append("Risk Alert: Loss combined with rising expenses may indicate financial stress.")

    return jsonify({"insights": insights_list, "csv": decrypted})


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(host='0.0.0.0', port=8090)
