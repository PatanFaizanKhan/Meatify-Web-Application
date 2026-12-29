from datetime import datetime, timezone

from app.models import Address, Delivery, Order, Payment, PaymentTransaction, User


def test_admin_dashboard_reports_paid_revenue_and_order_counts(client, admin_headers, db_session):
    now = datetime.now(timezone.utc)
    customer = User(
        email="dashboard-customer@example.com",
        password_hash="unused",
        full_name="Dashboard Customer",
    )
    db_session.add(customer)
    db_session.flush()
    address = Address(
        user_id=customer.id,
        recipient_name=customer.full_name,
        phone="+919876543210",
        line1="12 Example Road",
        pincode="560038",
    )
    db_session.add(address)
    db_session.flush()

    delivered = Order(
        order_number="DASH-COD-1",
        user_id=customer.id,
        address_id=address.id,
        pincode="560038",
        delivery_recipient_name=customer.full_name,
        delivery_phone=address.phone,
        delivery_line1=address.line1,
        status="delivered",
        payment_method="cod",
        payment_status="paid",
        subtotal_paise=57800,
        delivery_fee_paise=0,
        total_paise=57800,
        delivery_slot="Next available",
        created_at=now,
        updated_at=now,
    )
    captured = Order(
        order_number="DASH-ONLINE-1",
        user_id=customer.id,
        address_id=address.id,
        pincode="560038",
        delivery_recipient_name=customer.full_name,
        delivery_phone=address.phone,
        delivery_line1=address.line1,
        status="preparing",
        payment_method="razorpay",
        payment_status="paid",
        subtotal_paise=32900,
        delivery_fee_paise=0,
        total_paise=32900,
        delivery_slot="Next available",
        created_at=now,
        updated_at=now,
    )
    pending = Order(
        order_number="DASH-PENDING-1",
        user_id=customer.id,
        address_id=address.id,
        pincode="560038",
        delivery_recipient_name=customer.full_name,
        delivery_phone=address.phone,
        delivery_line1=address.line1,
        status="confirmed",
        payment_method="cod",
        payment_status="pending",
        subtotal_paise=28900,
        delivery_fee_paise=0,
        total_paise=28900,
        delivery_slot="Next available",
        created_at=now,
        updated_at=now,
    )
    db_session.add_all([delivered, captured, pending])
    db_session.flush()
    db_session.add(Delivery(
        order_id=delivered.id,
        status="delivered",
        delivered_at=now,
    ))
    payment = Payment(
        order_id=captured.id,
        provider="razorpay",
        amount_paise=captured.total_paise,
        status="captured",
    )
    db_session.add(payment)
    db_session.flush()
    db_session.add(PaymentTransaction(
        payment_id=payment.id,
        event_type="client_verification",
        amount_paise=captured.total_paise,
        status="captured",
        created_at=now,
    ))
    db_session.commit()

    response = client.get("/api/v1/admin/dashboard", headers=admin_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["total_orders"] == 3
    assert data["total_revenue_paise"] == 90700
    assert data["today_orders"] == 3
    assert data["today_revenue_paise"] == 90700
    assert data["pending_orders"] == 2
    assert data["completed_orders"] == 1

    report = client.get("/api/v1/admin/reports/sales?days=7", headers=admin_headers)
    assert report.status_code == 200
    assert len(report.json()) == 7
    assert report.json()[-1]["total_orders"] == 3
    assert report.json()[-1]["paid_orders"] == 2
    assert report.json()[-1]["revenue_paise"] == 90700
    assert client.get("/api/v1/admin/reports/sales?days=6", headers=admin_headers).status_code == 422
