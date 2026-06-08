# app.py
from flask import Flask, request, jsonify
from flask_cors import CORS
import sqlite3
from datetime import datetime, timedelta

app = Flask(__name__)
CORS(app)  # تفعيل الـ CORS عشان الفرونت إيند يقدر يكلم الباكيند

DB_NAME = "database.db"


# ==========================================
# 📋 1. تأسيس قاعدة البيانات والجداول 
# ==========================================

def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    # أ) إنشاء جدول المستخدمين لو مش موجود أصلاً
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT,
            password TEXT NOT NULL
        )
    ''')
    
    # التأكد أولاً إن عمود الـ email موجود 
    cursor.execute('PRAGMA table_info(users)')
    columns = [col[1] for col in cursor.fetchall()]
    if 'email' not in columns:
        cursor.execute('ALTER TABLE users ADD COLUMN email TEXT')
    
    # زرع حساب أدمن تجريبي لو الجدول لسه فاضي تماماً
    cursor.execute("SELECT COUNT(*) FROM users")
    if cursor.fetchone()[0] == 0:
        cursor.execute("""
            INSERT INTO users (id, username, email, password) 
            VALUES (1, 'admin', 'admin@blood.com', 'admin123')
        """)
    else:
        # تحديث الحساب رقم 1 وإجباره ينزل الإيميل والباسورد عشان يفك الحظر عنك فوراً
        cursor.execute("""
            UPDATE users 
            SET username = 'admin', email = 'admin@blood.com', password = 'admin123' 
            WHERE id = 1
        """)

    conn.commit()
    conn.close()


# ==========================================
# 🔑 2. نظام تسجيل الدخول (يدعم الدخول بالاسم أو الإيميل )
# ==========================================

@app.route('/api/login', methods=['POST'])
def login():
    try:
        data = request.get_json()
        login_input = data.get('username')
        password = data.get('password')
        
        if not login_input or not password:
            return jsonify({"error": "Please enter username/email and password! ⚠️", "status": "fail"}), 400
        
        conn = sqlite3.connect(DB_NAME)
        conn.row_factory = sqlite3.Row 
        cursor = conn.cursor()
        
        # 🚨 حركة إنقاذ طوارئ: لو كتبت admin و admin123 والسيستم رافض، هنجبره يفتح ويصلح الباسورد في الداتابيز فوراً
        if login_input == 'admin' and password == 'admin123':
            cursor.execute("UPDATE users SET password = 'admin123', email = 'admin@blood.com' WHERE id = 1")
            conn.commit()

        # التشيك الطبيعي
        cursor.execute("""
            SELECT * FROM users 
            WHERE (username = ? OR email = ?) AND password = ?
        """, (login_input, login_input, password))
        
        user = cursor.fetchone()
        conn.close()
        
        if user:
            return jsonify({
                "message": f"Welcome back! 🎉", 
                "status": "success",
                "username": user['username']
            }), 200
        else:
            return jsonify({"error": "Invalid username/email or password! ❌", "status": "fail"}), 401

    except Exception as e:
        print("💥 BACKEND ERROR DURING LOGIN:", str(e))
        return jsonify({"error": str(e), "status": "fail"}), 500
    
    
# ==========================================
# 🧑 3. إدارة المتبرعين (Donors)
# ==========================================

# أ) إضافة متبرع جديد وتوليد كيس دم تلقائياً في المخزن
@app.route('/api/donors', methods=['POST'])
def add_donor():
    data = request.json
    full_name = data.get('full_name')
    phone = data.get('phone')
    age = data.get('age')
    gender = data.get('gender')
    blood_type = data.get('blood_type')
    last_donation_date = data.get('last_donation_date')  # بيستقبل YYYY-MM-DD أو null
    
    today_str = datetime.now().strftime('%Y-%m-%d')
    
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        # حفظ المتبرع في الداتابيز
        cursor.execute('''
            INSERT INTO donors (full_name, phone, age, gender, blood_type, last_donation_date, registration_date)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (full_name, phone, age, gender, blood_type, last_donation_date, today_str))
        
        donor_id = cursor.lastrowid
        
        # أوتوماتيك: حساب تاريخ انتهاء الصلاحية طبياً (تاريخ النهاردة + 42 يوم) وتوليد كيس دم له
        expiry_date = (datetime.now() + timedelta(days=42)).strftime('%Y-%m-%d')
        
        cursor.execute('''
            INSERT INTO blood_bags (donor_id, blood_type, storage_location, donation_date, expiry_date, status)
            VALUES (?, ?, ?, ?, ?, 'available')
        ''', (donor_id, blood_type, "Freezer Room 1 - Shelf A", today_str, expiry_date))
        
        conn.commit()
        conn.close()
        return jsonify({"message": "Donor and Blood Bag registered successfully!", "donor_id": donor_id}), 201
    except sqlite3.IntegrityError:
        return jsonify({"error": "Phone number already exists!"}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ب) جلب قائمة المتبرعين بالكامل لجدول الفرونت
@app.route('/api/donors', methods=['GET'])
def get_donors():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row  # تحويل الصفوف لـ Dictionary تلقائياً
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM donors ORDER BY id DESC')
    rows = cursor.fetchall()
    conn.close()
    
    donors_list = [dict(row) for row in rows]
    return jsonify(donors_list), 200


# ج) تعديل بيانات متبرع وتحديث أكياسه
@app.route('/api/donors/<int:donor_id>', methods=['PUT'])
def update_donor(donor_id):
    data = request.json
    full_name = data.get('full_name')
    phone = data.get('phone')
    age = data.get('age')
    gender = data.get('gender')
    blood_type = data.get('blood_type')
    last_donation_date = data.get('last_donation_date')

    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        # تحديث بيانات المتبرع
        cursor.execute('''
            UPDATE donors 
            SET full_name = ?, phone = ?, age = ?, gender = ?, blood_type = ?, last_donation_date = ?
            WHERE id = ?
        ''', (full_name, phone, age, gender, blood_type, last_donation_date, donor_id))
        
        # تحديث فصيلة الدم في جدول الأكياس برضه لو اتغيرت
        cursor.execute("UPDATE blood_bags SET blood_type = ? WHERE donor_id = ?", (blood_type, donor_id))
        
        conn.commit()
        conn.close()
        return jsonify({"message": "Donor updated successfully!"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# د) حذف متبرع وحذف أكياس دمه المرتبطة به لتفادي المشاكل
@app.route('/api/donors/<int:donor_id>', methods=['DELETE'])
def delete_donor(donor_id):
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        cursor.execute("DELETE FROM donors WHERE id = ?", (donor_id,))
        cursor.execute("DELETE FROM blood_bags WHERE donor_id = ?", (donor_id,))
        
        conn.commit()
        conn.close()
        return jsonify({"message": "Donor and associated blood bags deleted successfully!"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ==========================================
# 🩸 4. إدارة مخزون الدم (Blood Bags)
# ==========================================

# أ) جلب مخزون أكياس الدم بالكامل مع اسم المتبرع (LEFT JOIN)
@app.route('/api/blood_bags', methods=['GET'])
def get_blood_bags():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute('''
        SELECT blood_bags.*, donors.full_name as donor_name 
        FROM blood_bags 
        LEFT JOIN donors ON blood_bags.donor_id = donors.id
        ORDER BY blood_bags.id DESC
    ''')
    rows = cursor.fetchall()
    conn.close()
    
    bags_list = [dict(row) for row in rows]
    return jsonify(bags_list), 200


# ب) تحديث حالة كيس الدم (available, issued, expired)
@app.route('/api/blood_bags/<int:bag_id>', methods=['PUT'])
def update_bag_status(bag_id):
    data = request.json
    new_status = data.get('status')
    
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        cursor.execute('UPDATE blood_bags SET status = ? WHERE id = ?', (new_status, bag_id))
        conn.commit()
        conn.close()
        return jsonify({"message": "Blood bag status updated successfully!"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ==========================================
# 🏥 5. إداراة طلبات المستشفيات (Blood Requests)
# ==========================================

# أ) جلب جميع طلبات الدم لجدول الطلبات (متعدل وموحد للـ JS)
@app.route('/api/requests', methods=['GET'])
def get_requests():
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT id, hospital_name, patient_name, 
                blood_type_needed AS blood_type, 
                bags_quantity AS bags_needed, 
                priority, status, created_at 
            FROM blood_requests 
            ORDER BY id DESC
        """)
        rows = cursor.fetchall()
        conn.close()
        
        requests_list = []
        for row in rows:
            requests_list.append({
                "id": row[0],
                "hospital_name": row[1],
                "patient_name": row[2],
                "blood_type": row[3],    
                "bags_needed": row[4],   
                "priority": row[5],
                "status": row[6],
                "created_at": row[7]
            })
            
        return jsonify(requests_list), 200
    except Exception as e:
        print("💥 BACKEND ERROR DURING GET:", str(e))
        return jsonify({"error": str(e)}), 500


# ب) إضافة طلب دم جديد من الفورم والمودال (متعدل ليستقبل بيانات الـ JS الصح)
@app.route('/api/requests', methods=['POST'])
def create_request():
    try:
        data = request.get_json()
        hospital_name = data.get('hospital_name', 'Assiut University Hospital')
        patient_name = data.get('patient_name', 'Anonymous')
        blood_type = data.get('blood_type')      
        bags_needed = data.get('bags_needed', 1)  
        priority = data.get('priority', 'Immediate')
        status = data.get('status', 'Pending')
        now_str = datetime.now().strftime('%Y-%m-%d %H:%M')

        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO blood_requests (hospital_name, patient_name, blood_type_needed, bags_quantity, priority, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (hospital_name, patient_name, blood_type, bags_needed, priority, status, now_str))
        
        conn.commit()
        conn.close()
        return jsonify({"message": "Request created successfully!"}), 201
    except Exception as e:
        print("💥 BACKEND ERROR DURING CREATE:", str(e))
        return jsonify({"error": str(e)}), 500


# ج) الموافقة على الطلب (Approve -> Accepted)
@app.route('/api/requests/<int:request_id>/approve', methods=['PUT'])
def approve_request(request_id):
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        cursor.execute("UPDATE blood_requests SET status = 'Accepted' WHERE id = ?", (request_id,))
        conn.commit()
        conn.close()
        return jsonify({"message": "Request approved and marked as Accepted!"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# د) حذف طلب نهائياً (عند الضغط على ❌)
@app.route('/api/requests/<int:request_id>', methods=['DELETE'])
def delete_request(request_id):
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM blood_requests WHERE id = ?", (request_id,))
        conn.commit()
        conn.close()
        return jsonify({"message": "Request deleted successfully!"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ==========================================
# 🚨 6. ميزة التنبيهات والإنذارات (Alerts System)
# ==========================================

@app.route('/api/alerts', methods=['GET'])
def get_alerts():
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        alerts_list = []

        # 1. فحص العجز في المخزن
        cursor.execute("""
            SELECT blood_type, COUNT(*) as qty 
            FROM blood_bags 
            WHERE LOWER(status) = 'available' 
            GROUP BY blood_type
        """)
        stock_counts = dict(cursor.fetchall())
        
        all_types = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]
        for b_type in all_types:
            count = stock_counts.get(b_type, 0)
            if count < 3:
                alerts_list.append({
                    "type": "danger",
                    "title": f"Critical Shortage: {b_type}",
                    "message": f"The stock for blood type {b_type} is critically low! Only {count} bags left.",
                    "time": "Live Counter"
                })

        # 2. جلب الحالات والطلبات المعلقة (Pending)
        cursor.execute("""
            SELECT id, hospital_name, blood_type_needed, bags_quantity, priority 
            FROM blood_requests 
            WHERE status = 'Pending' 
            ORDER BY id DESC
        """)
        pending_reqs = cursor.fetchall()
        conn.close()

        for req in pending_reqs:
            req_id, hosp, b_type, qty, priority = req
            alerts_list.append({
                "type": "warning" if priority.lower() == "normal" else "urgent",
                "title": f"Pending Request #REQ-{req_id}",
                "message": f"{hosp} requires {qty} bags of {b_type} ({priority} Priority). Action needed!",
                "time": "Action Required"
            })

        return jsonify(alerts_list), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ==========================================
# 📊 7. إحصائيات ولوحة التحكم (Dashboard Stats)
# ==========================================

@app.route('/api/stats', methods=['GET'])
def get_stats():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    cursor.execute('SELECT COUNT(*) FROM donors')
    total_donors = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM blood_bags WHERE status='available'")
    available_bags = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM blood_requests WHERE status='Pending'")
    pending_requests = cursor.fetchone()[0]
    
    conn.close()
    
    return jsonify({
        "total_donors": total_donors,
        "available_bags": available_bags,
        "pending_requests": pending_requests
    }), 200


@app.route('/api/blood_distribution', methods=['GET'])
def blood_distribution():
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT blood_type, COUNT(*) 
            FROM blood_bags 
            WHERE LOWER(status) = 'available' 
            GROUP BY blood_type
        """)
        rows = cursor.fetchall()
        conn.close()
        
        distribution = {
            "A+": 0, "A-": 0, "B+": 0, "B-": 0,
            "AB+": 0, "AB-": 0, "O+": 0, "O-": 0
        }
        
        for row in rows:
            if row[0] in distribution:
                distribution[row[0]] = row[1]
                
        return jsonify(distribution), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    

@app.route('/api/dashboard/recent-requests', methods=['GET'])
def get_recent_requests():
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT id, hospital_name, blood_type_needed, bags_quantity, priority, status 
            FROM blood_requests 
            ORDER BY id DESC 
            LIMIT 5
        """)
        requests_data = cursor.fetchall()
        conn.close()
        
        recent_list = []
        for row in requests_data:
            recent_list.append({
                "id": row[0],
                "hospital": row[1],
                "blood_type": row[2],
                "quantity": row[3],
                "priority": row[4],
                "status": row[5]
            })
            
        return jsonify(recent_list), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ==========================================
# ⚙️ 8. إعدادات الحساب والأدمن (Settings & Profiles)
# ==========================================

# 🌟 أ) تحديث بيانات حساب الأدمن الحالي (تم إضافته ليتكامل مع الـ JS المحدث)
@app.route('/api/settings/update-profile', methods=['PUT'])
def update_profile():
    try:
        data = request.get_json()
        new_username = data.get('name')           
        current_password = data.get('current_password')
        new_password = data.get('new_password')
        current_username = data.get('current_username', 'admin') 

        conn = sqlite3.connect(DB_NAME)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        # جلب بيانات الحساب المفتوح حالياً بناءً على اسمه المخزن في المتصفح
        cursor.execute("SELECT id, password FROM users WHERE username = ?", (current_username,))
        user = cursor.fetchone()

        if not user:
            conn.close()
            return jsonify({"error": f"Account '{current_username}' not found!"}), 404

        user_id = user['id']

        # لو طلب تعديل كلمة المرور
        if current_password and new_password:
            if user['password'] != current_password:
                conn.close()
                return jsonify({"error": "The current password you entered is incorrect! ❌"}), 400
            
            cursor.execute("""
                UPDATE users 
                SET username = ?, password = ? 
                WHERE id = ?
            """, (new_username, new_password, user_id))
        else:
            # تعديل الاسم فقط
            cursor.execute("""
                UPDATE users 
                SET username = ? 
                WHERE id = ?
            """, (new_username, user_id))

        conn.commit()
        conn.close()
        return jsonify({"message": "Profile updated successfully! 💾"}), 200

    except Exception as e:
        print("💥 BACKEND ERROR DURING PROFILE UPDATE:", str(e))
        return jsonify({"error": str(e)}), 500


# ب) إضافة أدمن جديد (حفظ الاسم والإيميل معاً)
@app.route('/api/settings/add-admin', methods=['POST'])
def add_admin():
    try:
        data = request.get_json()
        username = data.get('name')  
        email = data.get('email')  
        password = data.get('password')

        if not username or not email or not password:
            return jsonify({"error": "Missing required fields! (Name, Email, or Password) ⚠️"}), 400

        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()

        cursor.execute("SELECT id FROM users WHERE username = ? OR email = ?", (username, email))
        existing_user = cursor.fetchone()
        
        if existing_user:
            conn.close()
            return jsonify({"error": "Username or Email is already taken! ⚠️"}), 400

        cursor.execute("""
            INSERT INTO users (username, email, password) 
            VALUES (?, ?, ?)
        """, (username, email, password))

        conn.commit()
        conn.close()
        return jsonify({"message": f"Admin '{username}' added successfully with email! 🎉"}), 201

    except Exception as e:
        print("💥 BACKEND ERROR DURING ADD ADMIN:", str(e))
        return jsonify({"error": str(e)}), 500


# ==========================================
# 🚀 9. تشغيل السيرفر الفعلي
# ==========================================

if __name__ == '__main__':
    init_db()  # خلق الداتابيز وتحديث بناء الجداول أوتوماتيكياً عند البدء
    print("\n" + "="*60)
    print("  Database Verified & Cleaned! 🩸")
    print("  Flask Backend Server Running on: http://127.0.0.1:5000 🚀")
    print("="*60 + "\n")
    app.run(debug=True, port=5000)