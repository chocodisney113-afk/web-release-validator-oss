# Web Release Validator 日本語ガイド

静的HTMLサイトの公開前後を検証するローカルツールです。Python 3.10以上で動作し、
外部サービスやAPIキーは不要です。現在は正式版用ビルド v1.0.0、MITライセンスです。公開・リリースタグ作成は所有者の承認後に実施します。

## 使い方

```sh
# サンプルを検査
python3 validator.py audit examples/site --json sample.json --html sample.html

# 自分のサイトを検査（URLではなく、ビルド済みHTMLのフォルダを指定）
python3 validator.py audit ./dist --origin https://example.com --json before.json --html before.html

# 更新後
python3 validator.py audit ./dist-new --origin https://example.com --json after.json
python3 validator.py compare before.json after.json --json changes.json

# 自動テスト
python3 -m unittest discover -s tests -v
```

HTMLレポートをブラウザで開くと指摘内容が確認できます。レポートは検査対象フォルダ外に出力してください。
終了コードは0（エラーなし）、1（エラーあり・比較では新規エラー）、2（不正な引数など）です。

## できること

タイトル、説明文、H1、言語属性、重複ID、欠落した画像alt、内部リンク・アンカー・画像・スクリプト・CSS・メディア、
canonical、hreflangの基本検査と、HTMLの更新差分・新規指摘・解消済み指摘を確認できます。

## 制限

外部リンクの疎通やJavaScript描画、CSSやsrcset、独自サーバー設定、
完全なアクセシビリティ監査は対象外です。UTF-8の静的HTMLを対象とします。
差分にはHTMLと非隠しアセットのハッシュを使用します。hreflangは基本的な形式と内部URLのみを検査します。
サイトの秘密情報は取り込まないでください。レポートも公開前に内容を確認してください。
詳細は英語READMEを参照してください。
