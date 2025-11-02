import os
from pathlib import Path
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont
import boto3
from dotenv import load_dotenv

# 環境変数読み込み
load_dotenv('/Users/tanizawakenji/Documents/merumagafiles/.env')

# デバッグ出力
print("=== デバッグ: 環境変数確認 ===")
print(f"AWS_ACCESS_KEY_ID: {os.getenv('AWS_ACCESS_KEY_ID')[:10] if os.getenv('AWS_ACCESS_KEY_ID') else 'NOT SET'}...")
print(f"AWS_SECRET_ACCESS_KEY: {os.getenv('AWS_SECRET_ACCESS_KEY')[:10] if os.getenv('AWS_SECRET_ACCESS_KEY') else 'NOT SET'}...")
print(f"AWS_REGION: {os.getenv('AWS_REGION')}")

# AWS Polly クライアント
try:
    polly_client = boto3.client(
        'polly',
        region_name=os.getenv('AWS_REGION', 'ap-northeast-1'),
        aws_access_key_id=os.getenv('AWS_ACCESS_KEY_ID'),
        aws_secret_access_key=os.getenv('AWS_SECRET_ACCESS_KEY')
    )
    print("✅ AWS Polly クライアント初期化成功")
except Exception as e:
    print(f"❌ AWS Polly クライアント初期化失敗: {e}")
    exit(1)

# ファイルパス
BASE_DIR = Path('/Users/tanizawakenji/Documents/merumagafiles')
ARTICLE_FILE = BASE_DIR / 'article.txt'
OUTPUT_DIR = BASE_DIR / 'output'

# 出力ディレクトリ作成
OUTPUT_DIR.mkdir(exist_ok=True)

def extract_article_info():
    """article.txt からタイトルと本文を抽出"""
    if not ARTICLE_FILE.exists():
        print(f"❌ エラー: {ARTICLE_FILE} が見つかりません")
        return None, None, None
    
    with open(ARTICLE_FILE, 'r', encoding='utf-8') as f:
        content = f.read().strip()
    
    lines = content.split('\n')
    
    title = ""
    subtitle = ""
    body = ""
    body_started = False
    body_lines = []
    
    for i, line in enumerate(lines):
        if line.startswith('# '):
            title = line.replace('# ', '').strip()
        elif line.startswith('## '):
            subtitle = line.replace('## ', '').strip()
        elif not line.startswith('#') and line.strip() != '':  # 空行以外
            body_started = True
            body_lines.append(line)
        elif body_started and line.strip() == '':  # 空行
            body_lines.append(line)
        elif body_started:  # bodyが始まった後の行
            body_lines.append(line)
    
    body = '\n'.join(body_lines).strip()
    
    print(f"DEBUG: title='{title}'")
    print(f"DEBUG: subtitle='{subtitle}'")
    print(f"DEBUG: body_length={len(body)}")
    
    return title, subtitle, body

def generate_thumbnail(title, subtitle):
    """Pillow でサムネイル画像を生成"""
    
    # クリーム色背景（1200x630）
    img = Image.new('RGB', (1200, 630), color=(255, 250, 205))
    draw = ImageDraw.Draw(img)
    
    # フォント設定（Mac のデフォルト日本語フォント）
    try:
        title_font = ImageFont.truetype('/System/Library/Fonts/Hiragino Sans GB.ttc', 60)
        subtitle_font = ImageFont.truetype('/System/Library/Fonts/Hiragino Sans GB.ttc', 40)
        logo_font = ImageFont.truetype('/System/Library/Fonts/Hiragino Sans GB.ttc', 30)
    except:
        # フォールバック: システムフォント
        title_font = ImageFont.load_default()
        subtitle_font = ImageFont.load_default()
        logo_font = ImageFont.load_default()
    
    # テキスト配置
    draw.text((60, 150), title, fill=(0, 100, 0), font=title_font)
    draw.text((60, 320), subtitle, fill=(0, 0, 0), font=subtitle_font)
    
    # 右下にロゴテキスト（ピンク色）
    draw.text((850, 560), 'たにざわ整体通信\nプレミアム', fill=(255, 192, 203), font=logo_font)
    
    # 保存
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = OUTPUT_DIR / f'thumbnail_{timestamp}.png'
    img.save(output_path)
    print(f"✅ サムネイル生成: {output_path.name}")
    
    return output_path

def generate_audio(body):
    """Amazon Polly で音声生成（ニューラル、Takumi、1.2倍速）
    アプリ紹介部分は除外"""
    
    try:
        # 【趣味で作ったアプリのご紹介】以降を削除
        if '【趣味で作ったアプリのご紹介】' in body:
            body_for_audio = body.split('【趣味で作ったアプリのご紹介】')[0].strip()
        else:
            body_for_audio = body
        
        # SSML形式でラップ（1.2倍速）
        ssml_text = f'<speak><prosody rate="120%">{body_for_audio}</prosody></speak>'
        
        response = polly_client.synthesize_speech(
            Text=ssml_text,
            TextType='ssml',  # SSMLを使う指定
            OutputFormat='mp3',
            VoiceId='Takumi',  # 男性声
            Engine='neural'  # ニューラルエンジン
        )
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = OUTPUT_DIR / f'audio_{timestamp}.mp3'
        
        with open(output_path, 'wb') as f:
            f.write(response['AudioStream'].read())
        
        print(f"✅ 音声生成: {output_path.name} (Takumi, 1.2倍速, ニューラル)")
        return output_path
        
    except Exception as e:
        print(f"❌ 音声生成エラー: {e}")
        return None

def create_substack_template(title, subtitle, body):
    """Substack 用テンプレート生成（アプリ紹介を含む）"""
    
    template = f"""{title}

{subtitle}

{body}

---

【趣味で作ったアプリのご紹介】

整体とは全く関係ないのですが、趣味でアプリ開発をしていまして、
1秒動画を撮影できる「ClipFlow Video」というアプリを作りました。

日常のちょっとした瞬間を気軽に記録できるアプリです。
基本機能は無料ですので、もしご興味があれば試してみてください。

▶ ClipFlow Video（App Store）  
https://apps.apple.com/app/clipflow-video/id6752362535
"""
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = OUTPUT_DIR / f'substack_template_{timestamp}.md'
    
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(template)
    
    print(f"✅ Substack テンプレート生成: {output_path.name}")
    return output_path

def main():
    print("🚀 メルマガ自動化スクリプト開始\n")
    
    # 記事情報抽出
    title, subtitle, body = extract_article_info()
    
    if not title or not subtitle or not body:
        print("❌ 記事の抽出に失敗しました")
        return
    
    print(f"📝 タイトル: {title}")
    print(f"📝 サブタイトル: {subtitle}\n")
    
    # サムネイル生成
    thumbnail_path = generate_thumbnail(title, subtitle)
    
    # 音声生成
    audio_path = generate_audio(body)
    
    # Substack テンプレート生成
    template_path = create_substack_template(title, subtitle, body)
    
    print(f"\n✨ 完成！")
    print(f"📁 出力フォルダ: {OUTPUT_DIR}")
    print(f"\n次のステップ：")
    print(f"1. {audio_path.name} を Anchor にアップロード")
    print(f"2. Anchor の URL をコピー")
    print(f"3. {template_path.name} のテンプレートに URL をペースト")
    print(f"4. thumbnail_{audio_path.name.split('_')[1]} をサムネイルとして添付")
    print(f"5. Substack に投稿")

if __name__ == '__main__':
    main()
