def test_configured_pincode_is_serviceable(client):
    response = client.get("/api/v1/serviceability/560038")
    assert response.status_code == 200
    assert response.json() == {
        "pincode": "560038",
        "serviceable": True,
        "area": "Indiranagar",
        "city": "Bengaluru",
        "state": "Karnataka",
        "delivery_fee_paise": 2500,
        "minimum_order_paise": 49900,
        "free_delivery_threshold_paise": 50000,
        "estimated_delivery_minutes": 90,
    }


def test_delivery_quote_uses_free_delivery_threshold(client):
    below_threshold = client.get(
        "/api/v1/serviceability/560038",
        params={"subtotal_paise": 49999},
    )
    at_threshold = client.get(
        "/api/v1/serviceability/560038",
        params={"subtotal_paise": 50000},
    )
    assert below_threshold.json()["delivery_fee_paise"] == 2500
    assert at_threshold.json()["delivery_fee_paise"] == 0


def test_inactive_pincode_is_not_serviceable(client):
    response = client.get("/api/v1/serviceability/560999")
    assert response.status_code == 200
    assert response.json()["serviceable"] is False
    assert response.json()["delivery_fee_paise"] is None


def test_unknown_pincode_is_not_serviceable(client):
    response = client.get("/api/v1/serviceability/999999")
    assert response.status_code == 200
    assert response.json()["serviceable"] is False
    assert response.json()["area"] is None


def test_invalid_pincode_is_rejected(client):
    assert client.get("/api/v1/serviceability/56003x").status_code == 422
