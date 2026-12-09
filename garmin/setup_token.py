"""手元のパソコンで1回だけ動かす: Garmin にログインし、GitHub の Secret「GARMIN_TOKENS」に貼る文字列を作る。

  pip install -r garmin/requirements.txt
  python garmin/setup_token.py

2段階認証をオンにしている場合は、届いたコードを聞かれるので入力する。
出てきた文字列はパスワードと同じくらい大事なもの。チャットや公開の場所に貼らないこと。
"""

from getpass import getpass

from garminconnect import Garmin


def main() -> None:
    email = input("Garmin のメールアドレス: ").strip()
    password = getpass("パスワード(画面には出ません): ")
    api = Garmin(email, password, prompt_mfa=lambda: input("2段階認証のコード: ").strip())
    api.login()
    name = api.get_full_name()
    print(f"\nログインできました({name})。")
    print("下の1行をまるごと GitHub の Secret「GARMIN_TOKENS」に貼ってください:\n")
    print(api.client.dumps())


if __name__ == "__main__":
    main()
