import pytest
from database import Database

@pytest.fixture
def temp_db(tmp_path):
    """
    pytestのtmp_pathを使用して、テストごとに完全に隔離された一時フォルダ内に
    データベースを作成します。これによりファイルロックや他テストの残存データの競合を防ぎます。
    """
    db_file = tmp_path / "test_sesame_history.db"
    db = Database(str(db_file))
    return db

def test_database_initialization(temp_db):
    """
    データベースの初期化時にテーブルが作成され、総件数が0件であることを確認します。
    """
    assert temp_db.get_total_count() == 0

def test_database_insert_and_retrieval(temp_db):
    """
    履歴の新規挿入、取得、およびタイムスタンプ順のソートが正しく機能するか確認します。
    """
    # 1件目の挿入
    inserted1 = temp_db.insert_history(
        record_id="10001",
        history_type=3,  # BLE施錠
        timestamp=1609459200,  # 2021-01-01 00:00:00 UTC
        history_tag="BLE: ユーザーA"
    )
    assert inserted1 is True
    assert temp_db.get_total_count() == 1

    # 2件目の挿入（より新しいタイムスタンプ）
    inserted2 = temp_db.insert_history(
        record_id="10002",
        history_type=4,  # BLE解錠
        timestamp=1609459300,  # 2021-01-01 00:01:40 UTC
        history_tag="BLE: ユーザーB"
    )
    assert inserted2 is True
    assert temp_db.get_total_count() == 2

    # 履歴取得 (limit=10)
    history = temp_db.get_history(limit=10)
    assert len(history) == 2
    
    # タイムスタンプ降順（新しい順）で並んでいることを確認
    assert history[0]["id"] == "10002"  # より新しいタイムスタンプのレコードが先頭
    assert history[0]["history_type"] == 4
    assert history[0]["history_tag"] == "BLE: ユーザーB"

    assert history[1]["id"] == "10001"
    assert history[1]["history_type"] == 3
    assert history[1]["history_tag"] == "BLE: ユーザーA"

def test_database_duplicate_prevention(temp_db):
    """
    同一ID（record_id）の履歴を挿入しようとした際、重複エラーが回避され
    データベースに影響を与えない（インサートが無視される）ことを確認します。
    """
    # 初回挿入
    inserted = temp_db.insert_history(
        record_id="9999",
        history_type=5,  # オートロック
        timestamp=1609459200,
        history_tag="オートロック"
    )
    assert inserted is True
    assert temp_db.get_total_count() == 1

    # 重複IDでの挿入試行
    inserted_duplicate = temp_db.insert_history(
        record_id="9999",
        history_type=1,  # 異なるタイプ値
        timestamp=1609459500,  # 異なる時間
        history_tag="手動操作"
    )
    # 重複なので挿入されないはず
    assert inserted_duplicate is False
    # 総件数は増えていないはず
    assert temp_db.get_total_count() == 1

    # 取得データが初回のままであることを確認
    history = temp_db.get_history(limit=1)
    assert history[0]["id"] == "9999"
    assert history[0]["history_type"] == 5
    assert history[0]["history_tag"] == "オートロック"
