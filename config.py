import os
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    sesame_mac_address: str = Field(default="00:00:00:00:00:00", alias="SESAME_MAC_ADDRESS")
    sesame_secret_key: str = Field(default="00000000000000000000000000000000", alias="SESAME_SECRET_KEY")
    db_path: str = Field(default="sesame_history.db", alias="DB_PATH")
    sync_interval: int = Field(default=300, alias="SYNC_INTERVAL")
    web_host: str = Field(default="0.0.0.0", alias="WEB_HOST")
    web_port: int = Field(default=8000, alias="WEB_PORT")

    # .envファイルから設定を読み込む。環境変数が優先されます。
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

# 設定オブジェクトをインスタンス化
# デバイスアドレスや鍵が設定されていない場合でも、検証時や初期化時にエラーで落ちないようにデフォルト値を設けています。
settings = Settings()
