from src.sql.executor import MAX_ROWS, summarize_result, scrub_jargon


def _rows(n):
    # Giống dữ liệu chấm công tháng 8/2026: mỗi dòng 1 ngày.
    return [{"work_date": f"2026-08-{i:02d}", "clock_in": "07:55:00"} for i in range(1, n + 1)]


def test_dua_du_moi_dong_cho_llm_khong_cat_o_10():
    result = {"rows": _rows(22), "row_count": 22}
    summary = summarize_result(result, ["attendances"])
    assert "số dòng: 22" in summary
    assert summary.count('"work_date"') == 22
    assert '"2026-08-22"' in summary


def test_cham_tran_max_rows_thi_ghi_ro_co_the_con_du_lieu():
    summary = summarize_result({"rows": _rows(MAX_ROWS), "row_count": MAX_ROWS}, ["attendances"])
    assert "có thể còn dữ liệu chưa hiển thị" in summary


def test_chua_cham_tran_thi_khong_them_canh_bao():
    summary = summarize_result({"rows": _rows(MAX_ROWS - 1), "row_count": MAX_ROWS - 1}, ["attendances"])
    assert "có thể còn dữ liệu chưa hiển thị" not in summary


def test_scrub_khong_bien_so_dong_that_thanh_chua_co_du_lieu():
    assert scrub_jargon("Tháng 8 có 22 dòng.") == "Tháng 8 có 22 dòng."
    assert "chưa có dữ liệu" in scrub_jargon("Trả về 0 dòng.")
