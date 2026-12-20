"""Product photos and videos."""

from io import BytesIO

JPEG = b"\xff\xd8\xff\xe0" + b"0" * 64
MP4 = b"\x00\x00\x00\x18ftypisom" + b"0" * 64


def upload(shop, product: int, content: bytes, name: str = "x.bin"):
    return shop.client.post(
        f"/api/v1/admin/products/{product}/media",
        data={"file": (BytesIO(content), name), "alt_text": "vue"},
        headers=shop.headers,
        content_type="multipart/form-data",
    )


def test_several_images_and_a_video_are_served_and_removable(shop):
    supplier = shop.supplier()
    product = shop.product(shop.brand())
    shop.offer(product, supplier)
    second = upload(shop, product, JPEG).json["id"]
    video = upload(shop, product, MP4).json["id"]
    assert shop.publish(product).status_code == 204
    base = f"/api/v1/admin/products/{product}/media"
    assert shop.client.put(f"{base}/{second}/first", headers=shop.headers).status_code == 204

    public = shop.client.get("/api/v1/products/silk-wig").json
    assert public["images"][0]["url"].startswith("/media/")
    assert len(public["images"]) == 2 and len(public["videos"]) == 1
    url = "/api/v1" + public["videos"][0]["url"]
    partial = shop.client.get(url, headers={"Range": "bytes=0-3"})
    assert partial.status_code == 206 and partial.mimetype == "video/mp4"
    partial.close()

    assert shop.client.delete(f"{base}/{video}", headers=shop.headers).status_code == 200
    assert shop.client.get(url).status_code == 404


def test_content_decides_the_type_and_a_video_is_not_a_product_photo(shop):
    product = shop.product(shop.brand())
    assert upload(shop, product, b"<svg onload=alert(1)>", "photo.jpg").status_code == 415
    media = shop.client.get(f"/api/v1/admin/products/{product}", headers=shop.headers).json["media"]
    upload(shop, product, MP4)
    withdrawn = shop.client.delete(
        f"/api/v1/admin/products/{product}/media/{media[0]['id']}", headers=shop.headers
    )
    assert withdrawn.status_code == 200
    blocked = shop.publish(product)
    assert blocked.status_code == 409 and "image" in blocked.json["detail"]
    assert shop.client.get("/api/v1/media/..%2F..%2Fconftest.py").status_code == 404


def test_variants_can_be_added_removed_and_restocked(shop):
    supplier = shop.supplier()
    product = shop.product(shop.brand())
    shop.offer(product, supplier)
    assert shop.publish(product).status_code == 204
    base = f"/api/v1/admin/products/{product}"

    def view():
        return shop.client.get(base, headers=shop.headers).json

    def delete(variant: int):
        return shop.client.delete(f"/api/v1/admin/variants/{variant}", headers=shop.headers)

    first = view()["stored_variants"][0]
    assert delete(first["id"]).status_code == 409
    offer = first["offers"][0]["id"]
    changed = shop.client.patch(
        f"/api/v1/admin/offers/{offer}", json={"stock_quantity": 42}, headers=shop.headers
    )
    assert changed.status_code == 204
    assert view()["stored_variants"][0]["offers"][0]["stock"] == 42

    added = shop.client.post(
        f"{base}/variants",
        json={"sku": "SECOND", "name": "Long", "price": "10.00", "currency": "CAD"},
        headers=shop.headers,
    )
    assert added.status_code == 201
    assert view()["status"] == "PENDING_REVIEW"  # no stock for the new variant yet
    assert delete(added.json["id"]).status_code == 204
    assert len(view()["stored_variants"]) == 1
    assert shop.publish(product).status_code == 204


def test_generated_combinations_and_a_photo_per_colour(shop):
    product = shop.product(shop.brand())
    base = f"/api/v1/admin/products/{product}"

    def combo(sku: str, length: int, color: str) -> dict[str, object]:
        name = f"{length} po, {color}"
        return {"sku": sku, "name": name, "price": "90.00", "currency": "CAD", "color": color}

    batch = [combo("G-18-N", 18, "noir"), combo("G-22-N", 22, "noir")]
    for item, length in zip(batch, (18, 22), strict=True):
        item["length_inches"] = length
    added = shop.client.post(
        f"{base}/variants/batch", json={"variants": batch}, headers=shop.headers
    )
    assert added.status_code == 201 and len(added.json["ids"]) == 2
    # One reference already taken: none of the batch is created.
    again = [combo("G-18-B", 18, "brun"), combo("G-22-N", 22, "noir")]
    refused = shop.client.post(
        f"{base}/variants/batch", json={"variants": again}, headers=shop.headers
    )
    assert refused.status_code == 409
    stored = shop.client.get(base, headers=shop.headers).json["stored_variants"]
    assert sorted(v["sku"] for v in stored if v["sku"].startswith("G-")) == ["G-18-N", "G-22-N"]

    # The size is merged into the attributes; "" removes it.
    variant = added.json["ids"][0]
    edit = {"name": "18 po, noir", "price": "90.00", "attributes": {"size": "M"}}
    path = f"/api/v1/admin/variants/{variant}"
    assert shop.client.patch(path, json=edit, headers=shop.headers).status_code == 204
    edit["attributes"] = {"size": ""}
    assert shop.client.patch(path, json=edit, headers=shop.headers).status_code == 204
    stored = shop.client.get(base, headers=shop.headers).json["stored_variants"]
    assert next(v for v in stored if v["id"] == variant)["attributes"] == {}

    media = shop.client.get(base, headers=shop.headers).json["media"][0]["id"]
    tag = f"{base}/media/{media}/color"
    assert shop.client.put(tag, json={"color": " noir "}, headers=shop.headers).status_code == 204
    assert shop.client.get(base, headers=shop.headers).json["media"][0]["color"] == "noir"


def test_a_webp_photo_has_its_type_on_every_system(shop):
    root = shop.client.application.extensions["container"].media_service.store.root
    root.mkdir(parents=True, exist_ok=True)
    (root / "a.webp").write_bytes(b"x")
    assert shop.client.get("/api/v1/media/a.webp").mimetype == "image/webp"
