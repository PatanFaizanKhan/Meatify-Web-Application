import pytest


@pytest.mark.parametrize(
    ("image_path", "content_type"),
    [
        ("/product-images/chicken-breast.jpg", "image/jpeg"),
        ("/product-images/chicken-curry-cut-platter.jpg", "image/jpeg"),
        ("/product-images/chicken-boneless-cubes.jpg", "image/jpeg"),
        ("/product-images/chicken-keema.jpg", "image/jpeg"),
        ("/product-images/chicken-livers.jpg", "image/jpeg"),
        ("/product-images/mutton-boneless.jpg", "image/jpeg"),
        ("/product-images/mutton-curry-cuts.jpg", "image/jpeg"),
        ("/product-images/mutton-special-cuts.jpg", "image/jpeg"),
        ("/product-images/pomfret.png", "image/png"),
        ("/product-images/classic-eggs.jpg", "image/jpeg"),
        ("/product-images/chicken-category.jpg", "image/jpeg"),
        ("/product-images/mutton-category.jpg", "image/jpeg"),
        ("/product-images/fish-category.jpg", "image/jpeg"),
        ("/product-images/eggs-category.jpg", "image/jpeg"),
        ("/product-images/classic-eggs-bowl.jpg", "image/jpeg"),
        ("/product-images/mutton-curry-cut.jpg", "image/jpeg"),
        ("/product-images/mutton-keema-fresh.jpg", "image/jpeg"),
        ("/product-images/mutton-biryani-cuts.jpg", "image/jpeg"),
        ("/product-images/mutton-liver-fresh.jpg", "image/jpeg"),
    ],
)
def test_category_photos_are_served(client, image_path, content_type):
    response = client.get(image_path)

    assert response.status_code == 200
    assert response.headers["content-type"].split(";")[0] == content_type
