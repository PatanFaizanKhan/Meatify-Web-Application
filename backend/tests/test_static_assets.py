import pytest


@pytest.mark.parametrize(
    ("image_path", "content_type"),
    [
        ("/product-images/chicken-breast.jpg", "image/jpeg"),
        ("/product-images/goat-curry.jpg", "image/jpeg"),
        ("/product-images/pomfret.png", "image/png"),
        ("/product-images/white-eggs.jpg", "image/jpeg"),
    ],
)
def test_category_photos_are_served(client, image_path, content_type):
    response = client.get(image_path)

    assert response.status_code == 200
    assert response.headers["content-type"].split(";")[0] == content_type
