import numpy as np
import pytest

from dia_chi_34.batch import convert_table, read_table, to_frame
from dia_chi_34.match import FEATURES
from dia_chi_34.model import Converter, conformal_threshold, fit
from dia_chi_34.noise import KINDS, make, telex
from dia_chi_34.text import strip_accents, tokens
from dia_chi_34.web import create_app


@pytest.fixture(scope="module")
def converter():
    return Converter()


def wards(result):
    return [c["ward"] for c in result.choices]


def test_text_normalisation():
    assert strip_accents("Đường Hồ") == "duong ho"
    assert tokens("P.05, Q.1")[0] == ["phuong", "5", "quan", "1"]
    assert tokens("thị trấn Sa Pa")[0] == ["thitran", "sa", "pa"]


def test_telex_keys_are_undone():
    assert telex("Phường") == "phuwowngf"
    assert tokens("phuwowngf beens ngheej")[0] == ["phuong", "ben", "nghe"]


@pytest.mark.parametrize("text", ["Phường Phúc Xá, Quận Ba Đình, Hà Nội", "p phuc xa q ba dinh hn"])
def test_clean_and_abbreviated(converter, text):
    result = converter.convert(text)
    assert result.status == "chac_chan" and wards(result) == ["Phường Hồng Hà"]


def test_typo_keeps_the_right_ward(converter):
    assert wards(converter.convert("12 ng trai p ben thnah q1 hcm"))[0] == "Phường Bến Thành"


def test_name_that_looks_like_a_type(converter):
    result = converter.convert("Phường Phượng Sơn, Thị xã Chũ, Bắc Giang")
    assert "Phượng Sơn" in result.old[0]["address"]


def test_split_ward_returns_every_part(converter):
    result = converter.convert("Xã Tân Thạnh, Huyện Thới Lai, Cần Thơ")
    assert result.status == "can_chon"
    assert set(wards(result)) == {"Xã Trường Thành", "Xã Tân Thạnh"}
    assert all(c["split"] for c in result.choices)


def test_same_name_in_two_districts_is_not_guessed(converter):
    result = converter.convert("xa phu xuan, thanh hoa")
    assert result.status == "can_chon" and len(result.choices) >= 2


@pytest.mark.parametrize("text", ["Quận 1, TP HCM", "123", "!!!", "xin chào các bạn"])
def test_no_ward_is_never_certain(converter, text):
    assert converter.convert(text).status != "chac_chan"


@pytest.mark.parametrize("text", ["", "   ", "a" * 301, None])
def test_bad_input(converter, text):
    with pytest.raises(ValueError):
        converter.convert(text)


def test_every_old_unit_has_a_target(converter):
    targets = converter.matcher.gazetteer.targets
    assert len(targets) == 10040
    assert sum(len(t) > 1 for t in targets.values()) == 471
    assert len({t["province"] for ts in targets.values() for t in ts}) == 34


def test_fit_recovers_the_useful_feature():
    rng = np.random.default_rng(0)
    groups = [rng.normal(size=(5, 2)) for _ in range(200)]
    weights = fit(groups, [int(g[:, 0].argmax()) for g in groups])
    assert weights[0] > 1 and abs(weights[1]) < 0.5
    with pytest.raises(ValueError):
        fit([], [])


def test_conformal_threshold():
    values = np.arange(1, 100) / 100
    assert conformal_threshold(values, 0.05) == pytest.approx(0.05)
    assert conformal_threshold(values[:5], 0.01) == 0
    with pytest.raises(ValueError):
        conformal_threshold(values, 0)


def test_noise_is_reproducible(converter):
    unit = converter.matcher.gazetteer.units.iloc[100]
    for kind in KINDS:
        assert make(unit, kind, np.random.default_rng(1)) == make(unit, kind, np.random.default_rng(1))
    with pytest.raises(ValueError):
        make(unit, "la", np.random.default_rng(1))


def test_batch(converter):
    table = read_table('dia_chi\n"p phuc xa, q ba dinh, hn"\n""\n'.encode())
    frame = to_frame(convert_table(converter, table))
    assert frame.trang_thai.tolist() == ["Chắc chắn", "Không rõ"]
    with pytest.raises(ValueError, match="Không có cột"):
        convert_table(converter, table, "khac")
    with pytest.raises(ValueError):
        read_table(b"")


def test_model_features_must_match():
    with pytest.raises(ValueError):
        Converter({"features": {FEATURES[0]: 1.0}, "threshold": 0.5})


def test_web():
    client = create_app().test_client()
    assert "Phường Hồng Hà" in client.get("/?q=p phuc xa q ba dinh hn").text
    assert "<script>alert" not in client.get("/?q=<script>alert(1)</script>").text
    assert client.post("/batch").status_code == 400
    with open("examples/addresses.csv", "rb") as file:
        page = client.post("/batch", data={"file": (file, "a.csv")})
    assert page.status_code == 200 and "10 địa chỉ" in page.text
