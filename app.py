import streamlit as st
from sqlalchemy import select, func
from database import init_db, SessionLocal, User, Product, Order, OrderItem
from auth import hash_password, verify_password
from datetime import datetime, date
import pandas as pd

st.set_page_config(page_title="Atelier Tea | POS", page_icon="🧋", layout="wide", initial_sidebar_state="expanded")

NAVY = "#142B46"
GOLD = "#B38A50"
CREAM = "#F7F5F0"
INK = "#1F2937"
MUTED = "#81796D"

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Playfair+Display:wght@500;600;700&display=swap');
:root { --navy:#142B46; --gold:#B38A50; --cream:#F7F5F0; }
html, body, [class*="css"] { font-family:'DM Sans',sans-serif; }
.stApp { background:#FAF9F6; color:#1F2937; }
header[data-testid="stHeader"] { background:rgba(250,249,246,.9); }
.block-container { padding-top:1.25rem; max-width:1500px; }
h1,h2,h3 { font-family:'Playfair Display',serif !important; color:var(--navy); }
.brandmark { text-align:center; color:var(--navy); font-family:'Playfair Display',serif; font-size:2rem; font-weight:700; letter-spacing:.08em; line-height:1; }
.brand-sub { text-align:center; color:var(--gold); font-size:.65rem; letter-spacing:.34em; margin-top:.25rem; }
.topline { border-top:1px solid #E7E1D7; border-bottom:1px solid #E7E1D7; padding:.7rem 0; margin:.7rem 0 1.3rem; }
.eyebrow { color:var(--gold); letter-spacing:.22em; font-size:.68rem; font-weight:700; text-transform:uppercase; }
.hero { background:linear-gradient(110deg,#142B46 0%,#203D5B 68%,#38566B 100%); color:#fff; border-radius:16px; padding:1.6rem 1.8rem; margin-bottom:1.2rem; }
.hero h1 { color:#fff !important; margin:.25rem 0; font-size:2rem; }
.hero p { color:#E7E1D7; margin:0; }
.metric { background:#fff; border:1px solid #EAE5DC; border-radius:14px; padding:1rem 1.1rem; }
.metric-label { color:#81796D; font-size:.78rem; }
.metric-value { color:#142B46; font-family:'Playfair Display',serif; font-size:1.55rem; font-weight:700; }
.product-card { background:#fff; border:1px solid #EAE5DC; border-radius:14px; padding:.65rem; min-height:100%; }
.product-img { height:125px; border-radius:10px; display:flex; align-items:center; justify-content:center; font-size:3.4rem; background:linear-gradient(135deg,#F3EBDD,#E8E0D2); }
.product-name { color:#142B46; font-weight:700; margin:.55rem 0 .15rem; }
.product-desc { color:#81796D; font-size:.75rem; min-height:2.1rem; }
.price { color:#A27A42; font-weight:700; }
div.stButton > button { border-radius:9px; border:1px solid #D8C9B2; color:#142B46; background:#fff; font-weight:600; }
div.stButton > button[kind="primary"] { background:#142B46; color:white; border-color:#142B46; }
div.stButton > button:hover { border-color:#B38A50; color:#A27A42; }
section[data-testid="stSidebar"] { background:#F3F0E9; border-right:1px solid #E7E1D7; }
section[data-testid="stSidebar"] h1, section[data-testid="stSidebar"] h2 { font-family:'Playfair Display',serif !important; }
div[data-testid="stDataFrame"] { border:1px solid #EAE5DC; border-radius:10px; }
hr { border-color:#E7E1D7; }
.small-muted { color:#81796D; font-size:.8rem; }
</style>
""", unsafe_allow_html=True)

init_db()

def money(v):
    return f"{int(v or 0):,}".replace(",", ".") + " đ"

def get_session():
    return SessionLocal()

def seed_products(db):
    if db.scalar(select(func.count(Product.id))) == 0:
        samples = [
            ("Trà sữa truyền thống","Trà đen, sữa tươi",39000,"🧋","Trà sữa"),
            ("Ô long sữa","Ô long rang, kem sữa",45000,"🍵","Trà sữa"),
            ("Matcha latte","Matcha Nhật, sữa tươi",49000,"🍃","Latte"),
            ("Trà đào cam sả","Đào, cam tươi, sả",42000,"🍑","Trà trái cây"),
            ("Trà vải hoa hồng","Vải, trà hoa hồng",45000,"🌹","Trà trái cây"),
            ("Cacao kem muối","Cacao đậm vị, kem muối",47000,"🍫","Đá xay"),
            ("Hồng trà macchiato","Hồng trà, kem cheese",44000,"☕","Trà sữa"),
            ("Dâu sữa tươi","Dâu tươi, sữa",49000,"🍓","Latte"),
        ]
        for name, desc, price, emoji, category in samples:
            db.add(Product(name=name, description=desc, price=price, emoji=emoji, category=category, active=True))
        db.commit()

def ensure_admin(db):
    admin = db.scalar(select(User).where(User.username == "admin"))
    if not admin:
        # Change these credentials immediately after first login.
        import os
        username = os.getenv("INITIAL_ADMIN_USERNAME", "admin")
        password = os.getenv("INITIAL_ADMIN_PASSWORD", "ChangeMe123!")
        if not db.scalar(select(User).where(User.username == username)):
            db.add(User(username=username, full_name="Quản trị viên", password_hash=hash_password(password), role="admin", active=True))
            db.commit()

with get_session() as db:
    seed_products(db)
    ensure_admin(db)

if "user_id" not in st.session_state:
    st.session_state.user_id = None
if "cart" not in st.session_state:
    st.session_state.cart = {}
if "category" not in st.session_state:
    st.session_state.category = "Tất cả"

def login_screen():
    st.markdown('<div class="brandmark">ATELIER TEA</div><div class="brand-sub">A LITTLE LUXURY IN EVERY CUP</div>', unsafe_allow_html=True)
    st.markdown("<br>", unsafe_allow_html=True)
    left, center, right = st.columns([1,1.05,1])
    with center:
        st.markdown('<div class="hero"><div class="eyebrow">WELCOME BACK</div><h1>Không gian bán hàng</h1><p>Đăng nhập để bắt đầu ca làm việc của bạn.</p></div>', unsafe_allow_html=True)
        with st.form("login"):
            username = st.text_input("Tên đăng nhập")
            password = st.text_input("Mật khẩu", type="password")
            submitted = st.form_submit_button("Đăng nhập", type="primary", use_container_width=True)
        if submitted:
            with get_session() as db:
                user = db.scalar(select(User).where(User.username == username.strip(), User.active == True))
                if user and verify_password(password, user.password_hash):
                    st.session_state.user_id = user.id
                    st.rerun()
                else:
                    st.error("Tên đăng nhập hoặc mật khẩu không đúng.")

if st.session_state.user_id is None:
    login_screen()
    st.stop()

with get_session() as db:
    current_user = db.get(User, st.session_state.user_id)
    if not current_user or not current_user.active:
        st.session_state.user_id = None
        st.rerun()
    role = current_user.role
    username = current_user.full_name

with st.sidebar:
    st.markdown('<div class="brandmark" style="font-size:1.45rem">ATELIER TEA</div><div class="brand-sub">POINT OF SALE</div>', unsafe_allow_html=True)
    st.write("")
    st.caption(f"Xin chào, **{username}**")
    if role == "admin":
        page = st.radio("ĐIỀU HƯỚNG", ["Bán hàng", "Tổng quan", "Hóa đơn", "Sản phẩm", "Nhân viên"], label_visibility="visible")
    else:
        page = st.radio("ĐIỀU HƯỚNG", ["Bán hàng", "Hóa đơn"], label_visibility="visible")
    st.divider()
    st.caption("CA LÀM VIỆC")
    st.write(datetime.now().strftime("%d/%m/%Y"))
    if st.button("Đăng xuất", use_container_width=True):
        st.session_state.user_id = None
        st.session_state.cart = {}
        st.rerun()

def add_to_cart(product_id):
    st.session_state.cart[product_id] = st.session_state.cart.get(product_id, 0) + 1

def render_sales():
    st.markdown('<div class="hero"><div class="eyebrow">THE DAILY COLLECTION</div><h1>Mỗi ly trà, một khoảnh khắc riêng.</h1><p>Chọn thức uống yêu thích và tạo hóa đơn chỉ trong vài thao tác.</p></div>', unsafe_allow_html=True)
    c1,c2 = st.columns([2,1])
    with c1:
        st.markdown("### Bộ sưu tập thức uống")
        search = st.text_input("⌕  Tìm kiếm sản phẩm", placeholder="Nhập tên thức uống...")
    with c2:
        st.markdown("### ")
        st.session_state.category = st.selectbox("Danh mục", ["Tất cả","Trà sữa","Trà trái cây","Latte","Đá xay"], label_visibility="collapsed")
    with get_session() as db:
        query = select(Product).where(Product.active == True)
        products = db.scalars(query.order_by(Product.name)).all()
        products = [p for p in products if (st.session_state.category == "Tất cả" or p.category == st.session_state.category) and search.lower() in p.name.lower()]
        cols = st.columns(3)
        for i,p in enumerate(products):
            with cols[i%3]:
                st.markdown(f'<div class="product-card"><div class="product-img">{p.emoji or "🧋"}</div><div class="product-name">{p.name}</div><div class="product-desc">{p.description or p.category}</div><div class="price">{money(p.price)}</div></div>', unsafe_allow_html=True)
                if st.button("＋ Thêm vào hóa đơn", key=f"add_{p.id}", use_container_width=True):
                    add_to_cart(p.id)
                    st.toast(f"Đã thêm {p.name}")
                    st.rerun()
    st.divider()
    st.markdown("### Hóa đơn hiện tại")
    if not st.session_state.cart:
        st.info("Chưa có sản phẩm. Hãy chọn thức uống từ bộ sưu tập.")
        return
    with get_session() as db:
        cart_rows=[]
        total=0
        for pid, qty in list(st.session_state.cart.items()):
            p=db.get(Product,pid)
            if not p: continue
            subtotal=p.price*qty
            total+=subtotal
            cart_rows.append((p,qty,subtotal))
        for p,qty,subtotal in cart_rows:
            a,b,c,d=st.columns([4,1,1,1])
            a.write(f"**{p.name}**")
            b.write(f"x {qty}")
            c.write(money(subtotal))
            if d.button("Xóa", key=f"remove_{p.id}"):
                del st.session_state.cart[p.id]
                st.rerun()
        x,y,z=st.columns([2,2,2])
        with z:
            st.markdown(f'<div class="metric"><div class="metric-label">TỔNG THANH TOÁN</div><div class="metric-value">{money(total)}</div></div>', unsafe_allow_html=True)
            customer=st.text_input("Tên khách hàng (không bắt buộc)")
            note=st.text_input("Ghi chú đơn hàng")
            payment=st.selectbox("Phương thức thanh toán",["Tiền mặt","Chuyển khoản","Thẻ"])
            discount=st.number_input("Giảm giá (đ)",min_value=0,max_value=int(total),step=1000)
            final_total=max(0,total-int(discount))
            st.caption(f"Khách cần thanh toán: **{money(final_total)}**")
            if st.button("Hoàn tất & lưu hóa đơn", type="primary", use_container_width=True):
                try:
                    order=Order(customer_name=customer.strip() or "Khách lẻ", staff_id=current_user.id, subtotal=total, discount=int(discount), total=final_total, payment_method=payment, note=note, status="paid", created_at=datetime.utcnow())
                    db.add(order)
                    db.flush()
                    for p,qty,subtotal in cart_rows:
                        db.add(OrderItem(order_id=order.id, product_id=p.id, product_name=p.name, unit_price=p.price, quantity=qty, line_total=subtotal))
                    db.commit()
                    order_id=order.id
                    st.session_state.cart={}
                    st.success(f"Đã lưu hóa đơn #{order_id} thành công!")
                    st.rerun()
                except Exception as e:
                    db.rollback()
                    st.error(f"Không thể lưu hóa đơn: {e}")

def render_overview():
    st.markdown('<div class="hero"><div class="eyebrow">BUSINESS OVERVIEW</div><h1>Tổng quan kinh doanh</h1><p>Theo dõi nhịp vận hành của cửa hàng.</p></div>', unsafe_allow_html=True)
    today=date.today()
    with get_session() as db:
        orders=db.scalars(select(Order).where(func.date(Order.created_at)==today.isoformat(), Order.status=="paid")).all()
        revenue=sum(o.total for o in orders)
        count=len(orders)
        avg=revenue/count if count else 0
        p1,p2,p3=st.columns(3)
        for col,label,val in [(p1,"DOANH THU HÔM NAY",money(revenue)),(p2,"SỐ HÓA ĐƠN",str(count)),(p3,"GIÁ TRỊ TRUNG BÌNH",money(avg))]:
            with col: st.markdown(f'<div class="metric"><div class="metric-label">{label}</div><div class="metric-value">{val}</div></div>',unsafe_allow_html=True)
        st.markdown("### Doanh thu 7 ngày gần nhất")
        rows=[]
        for i in range(6,-1,-1):
            d=today-pd.Timedelta(days=i)
            ds=d.date() if hasattr(d,"date") else d
            rev=sum(o.total for o in db.scalars(select(Order).where(func.date(Order.created_at)==str(ds),Order.status=="paid")).all())
            rows.append({"Ngày":str(ds),"Doanh thu":rev})
        st.bar_chart(pd.DataFrame(rows).set_index("Ngày"))
        st.markdown("### Sản phẩm bán chạy")
        top=db.execute(select(OrderItem.product_name,func.sum(OrderItem.quantity).label("qty")).join(Order,Order.id==OrderItem.order_id).where(Order.status=="paid").group_by(OrderItem.product_name).order_by(func.sum(OrderItem.quantity).desc()).limit(5)).all()
        st.dataframe(pd.DataFrame([{"Sản phẩm":r[0],"Số lượng":r[1]} for r in top]),use_container_width=True,hide_index=True)

def render_orders():
    st.markdown("## Lịch sử hóa đơn")
    with get_session() as db:
        orders=db.scalars(select(Order).order_by(Order.created_at.desc()).limit(300)).all()
        if not orders:
            st.info("Chưa có hóa đơn.")
            return
        data=[{"Mã bill":o.id,"Thời gian":o.created_at.strftime("%d/%m/%Y %H:%M"),"Khách hàng":o.customer_name,"Tổng tiền":money(o.total),"Thanh toán":o.payment_method,"Trạng thái":o.status} for o in orders]
        st.dataframe(pd.DataFrame(data),use_container_width=True,hide_index=True)
        selected=st.number_input("Nhập mã hóa đơn để xem chi tiết",min_value=1,step=1)
        if st.button("Xem chi tiết"):
            order=db.get(Order,int(selected))
            if order:
                st.write(f"**Hóa đơn #{order.id} · {order.customer_name}**")
                st.write(f"Nhân viên: {order.staff.full_name if order.staff else 'N/A'}")
                items=[{"Sản phẩm":i.product_name,"Đơn giá":money(i.unit_price),"SL":i.quantity,"Thành tiền":money(i.line_total)} for i in order.items]
                st.dataframe(pd.DataFrame(items),use_container_width=True,hide_index=True)
                st.write(f"**Tổng thanh toán: {money(order.total)}**")
            else: st.warning("Không tìm thấy hóa đơn.")

def render_products():
    st.markdown("## Quản lý sản phẩm")
    with get_session() as db:
        with st.form("new_product"):
            st.markdown("### Thêm sản phẩm")
            a,b=st.columns(2)
            name=a.text_input("Tên sản phẩm")
            price=b.number_input("Giá bán (đ)",min_value=0,step=1000)
            desc=a.text_input("Mô tả")
            category=b.selectbox("Danh mục",["Trà sữa","Trà trái cây","Latte","Đá xay"])
            emoji=a.text_input("Biểu tượng minh họa",value="🧋",max_chars=8)
            submit=st.form_submit_button("Thêm sản phẩm",type="primary")
        if submit:
            if name.strip() and price>0:
                db.add(Product(name=name.strip(),description=desc,price=int(price),category=category,emoji=emoji,active=True))
                db.commit()
                st.success("Đã thêm sản phẩm.")
                st.rerun()
            else: st.error("Vui lòng nhập tên và giá bán hợp lệ.")
        st.divider()
        products=db.scalars(select(Product).order_by(Product.id.desc())).all()
        st.dataframe(pd.DataFrame([{"ID":p.id,"Tên":p.name,"Danh mục":p.category,"Giá":money(p.price),"Đang bán":p.active} for p in products]),use_container_width=True,hide_index=True)
        st.caption("Bản khởi đầu: thêm sản phẩm và xem danh sách. Có thể bổ sung chỉnh sửa, ảnh sản phẩm và topping ở bước tiếp theo.")

def render_staff():
    st.markdown("## Quản lý nhân viên")
    with get_session() as db:
        with st.form("new_staff"):
            a,b=st.columns(2)
            username=a.text_input("Tên đăng nhập mới")
            fullname=b.text_input("Họ tên")
            password=a.text_input("Mật khẩu tạm",type="password")
            role=b.selectbox("Vai trò",["staff","admin"],format_func=lambda x:"Nhân viên" if x=="staff" else "Admin")
            submit=st.form_submit_button("Tạo tài khoản",type="primary")
        if submit:
            if not username.strip() or not fullname.strip() or len(password)<8:
                st.error("Nhập đầy đủ thông tin. Mật khẩu tối thiểu 8 ký tự.")
            elif db.scalar(select(User).where(User.username==username.strip())):
                st.error("Tên đăng nhập đã tồn tại.")
            else:
                db.add(User(username=username.strip(),full_name=fullname.strip(),password_hash=hash_password(password),role=role,active=True))
                db.commit()
                st.success("Đã tạo tài khoản.")
                st.rerun()
        st.divider()
        users=db.scalars(select(User).order_by(User.id)).all()
        st.dataframe(pd.DataFrame([{"ID":u.id,"Tên đăng nhập":u.username,"Họ tên":u.full_name,"Vai trò":u.role,"Hoạt động":u.active} for u in users]),use_container_width=True,hide_index=True)

if page=="Bán hàng": render_sales()
elif page=="Tổng quan": render_overview()
elif page=="Hóa đơn": render_orders()
elif page=="Sản phẩm": render_products()
elif page=="Nhân viên": render_staff()
