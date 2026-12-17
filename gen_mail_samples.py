#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
合成メールデータ生成スクリプト(データセンター運用窓口向け)

出力:
  mail_samples.csv     送信日時,件名,送信者メールアドレス,本文 (4列のみ)
  mail_answer_key.csv  正解ラベル等 (row_no は mail_samples.csv のデータ行番号, 1始まり)

方針:
  * 分類器の都合ではなく「取引先・担当者・書式・文体・時期」という世界モデルから生成する。
  * 管球交換/空調温度変更は取引先ごとの固定書式(複数方言・改定あり)。問い合わせは多数の場面を自由文で生成。
  * 難問は別枠(--challenging)で、17種類のパターンを混ぜる。

使い方:
  python3 gen_mail_samples.py --normal 6000 --challenging 800 --seed 20261215 --outdir out
  (難問の件数は --challenging を変えると17タイプの比率を保ったまま増減する)
"""
import argparse
import csv
import datetime as dt
import itertools
import os
import random
from collections import Counter
from types import SimpleNamespace as NS

rng = random.Random(0)
WD = "月火水木金土日"
CENTER_ADDR = "ops-desk@fm-center.example"
START = dt.date(2025, 12, 1)
END = dt.date(2026, 11, 30)
L_BULB, L_AC, L_INQ = "管球交換", "空調温度変更", "問い合わせ"
UID = itertools.count(1)


def rc(seq):
    return rng.choice(seq)


def rp(p):
    return rng.random() < p


def ri(a, b):
    return rng.randint(a, b)


def wc(items, weights):
    return rng.choices(items, weights=weights, k=1)[0]


_ZEN = str.maketrans("0123456789", "０１２３４５６７８９")


def zen(s):
    return s.translate(_ZEN)


# ----------------------------------------------------------------------------
# データ(名前・会社・施設など。すべて架空。ドメインは .example、電話は未割当番号)
# ----------------------------------------------------------------------------
SURNAMES = [("佐藤", "sato"), ("鈴木", "suzuki"), ("高橋", "takahashi"), ("田中", "tanaka"), ("伊藤", "ito"),
            ("渡辺", "watanabe"), ("山本", "yamamoto"), ("中村", "nakamura"), ("小林", "kobayashi"), ("加藤", "kato"),
            ("吉田", "yoshida"), ("山田", "yamada"), ("佐々木", "sasaki"), ("山口", "yamaguchi"), ("松本", "matsumoto"),
            ("井上", "inoue"), ("木村", "kimura"), ("林", "hayashi"), ("斎藤", "saito"), ("清水", "shimizu"),
            ("山崎", "yamazaki"), ("森", "mori"), ("池田", "ikeda"), ("橋本", "hashimoto"), ("阿部", "abe"),
            ("石川", "ishikawa"), ("山下", "yamashita"), ("中島", "nakajima"), ("石井", "ishii"), ("小川", "ogawa"),
            ("前田", "maeda"), ("岡田", "okada"), ("長谷川", "hasegawa"), ("藤田", "fujita"), ("後藤", "goto"),
            ("近藤", "kondo"), ("村上", "murakami"), ("遠藤", "endo"), ("青木", "aoki"), ("坂本", "sakamoto"),
            ("福田", "fukuda"), ("太田", "ota"), ("西村", "nishimura"), ("藤井", "fujii"), ("岡本", "okamoto"),
            ("三浦", "miura"), ("金子", "kaneko"), ("原田", "harada"), ("竹内", "takeuchi"), ("和田", "wada"),
            ("中野", "nakano"), ("柴田", "shibata"), ("酒井", "sakai"), ("工藤", "kudo"), ("横山", "yokoyama"),
            ("宮崎", "miyazaki"), ("内田", "uchida"), ("高木", "takagi"), ("安藤", "ando"), ("谷口", "taniguchi"),
            ("大野", "ono"), ("丸山", "maruyama"), ("今井", "imai"), ("河野", "kono"), ("上田", "ueda"),
            ("武田", "takeda"), ("杉山", "sugiyama"), ("野口", "noguchi"), ("松井", "matsui"), ("菊地", "kikuchi"),
            ("大塚", "otsuka"), ("平野", "hirano"), ("久保", "kubo")]
GIVEN = [("太郎", "taro"), ("健一", "kenichi"), ("美咲", "misaki"), ("翔太", "shota"), ("大輔", "daisuke"),
         ("愛", "ai"), ("直樹", "naoki"), ("優子", "yuko"), ("拓也", "takuya"), ("恵", "megumi"), ("誠", "makoto"),
         ("由美", "yumi"), ("浩二", "koji"), ("麻衣", "mai"), ("亮", "ryo"), ("真理", "mari"), ("和也", "kazuya"),
         ("彩", "aya"), ("隆", "takashi"), ("沙織", "saori"), ("裕太", "yuta"), ("千尋", "chihiro"),
         ("慎一", "shinichi"), ("明美", "akemi")]
TEAM_NAMES = [("インフラ運用チーム", "infra-ops"), ("システム運用グループ", "sys-ops"), ("ネットワーク運用チーム", "nw-ops"),
              ("DC運用担当", "dc-ops"), ("情報システム部", "it-support"), ("基盤運用課", "kiban"), ("SREチーム", "sre-team")]

COMPANY_DEFS = [
    ("株式会社北斗システムズ", "北斗システムズ", "hokuto-sys"), ("東洋ネットワークス株式会社", "東洋ネットワークス", "toyo-net"),
    ("さくらクラウド株式会社", "さくらクラウド", "sakura-cloud"), ("日本メディカルデータ株式会社", "日本メディカルデータ", "nm-data"),
    ("グリーンロジスティクス株式会社", "グリーンロジ", "green-logi"), ("フロンティア証券株式会社", "フロンティア証券", "frontier-sec"),
    ("株式会社みらいペイメント", "みらいペイメント", "mirai-pay"), ("アルファ通信株式会社", "アルファ通信", "alpha-tsushin"),
    ("みどり製薬株式会社", "みどり製薬", "midori-ph"), ("株式会社ネクストゲート", "ネクストゲート", "nextgate"),
    ("大和インフォメーション株式会社", "大和インフォ", "yamato-info"), ("株式会社ブルーウェーブ", "ブルーウェーブ", "bluewave"),
    ("オリエント電機株式会社", "オリエント電機", "orient-denki"), ("株式会社ひかりメディア", "ひかりメディア", "hikari-media"),
    ("株式会社アクセルネット", "アクセルネット", "accel-net"), ("合同会社シグマラボ", "シグマラボ", "sigma-lab"),
    ("株式会社カナタ物流", "カナタ物流", "kanata-logi"), ("ユニバース保険株式会社", "ユニバース保険", "universe-ins"),
    ("株式会社テラスデータ", "テラスデータ", "terrace-data"), ("株式会社マルナカ商事", "マルナカ商事", "marunaka"),
    ("株式会社コスモ情報", "コスモ情報", "cosmo-joho"), ("ハーバー銀行システム株式会社", "ハーバー銀行システム", "harbor-bank"),
    ("株式会社ライトスタッフ", "ライトスタッフ", "lightstaff"), ("株式会社エコーアナリティクス", "エコーアナリティクス", "echo-analytics"),
    ("株式会社サンライズソフト", "サンライズソフト", "sunrise-soft"), ("北関東電力サービス株式会社", "北関東電力サービス", "kitakanto-ps"),
    ("株式会社ミナトゲームス", "ミナトゲームス", "minato-games"), ("株式会社アストラリテール", "アストラリテール", "astra-retail"),
    ("丸川通信株式会社", "丸川通信", "marukawa-tsushin"), ("株式会社ノースポイント", "ノースポイント", "northpoint"),
    ("株式会社ヘリオスネット", "ヘリオスネット", "helios-net"), ("株式会社トライアングル", "トライアングル", "triangle"),
    ("株式会社ゼニスデータ", "ゼニスデータ", "zenith-data"), ("扶桑コンピュータ株式会社", "扶桑コンピュータ", "fuso-comp"),
    ("株式会社オーシャンリンク", "オーシャンリンク", "ocean-link"), ("株式会社ペガサスワークス", "ペガサスワークス", "pegasus-works"),
]
VENDOR_DEFS = [
    ("株式会社東都設備工業", "東都設備", "toto-setsubi"), ("関東ネットワーク工事株式会社", "関東ネットワーク工事", "kanto-nwk"),
    ("株式会社サンエイ電設", "サンエイ電設", "san-ei-densetsu"), ("日新ファシリティサービス株式会社", "日新FS", "nissin-fs"),
    ("株式会社アイロジスティクス", "アイロジ", "i-logi"), ("ミライ空調サービス株式会社", "ミライ空調", "mirai-kucho"),
]
FACILITIES = [
    ("東京第1データセンター", ["東京第1DC", "東京1DC", "TK1"]), ("東京第2データセンター", ["東京第2DC", "東京2DC", "TK2"]),
    ("横浜データセンター", ["横浜DC", "YK1"]), ("大阪データセンター", ["大阪DC", "OS1"]),
    ("千葉データセンター", ["千葉DC", "CB1"]), ("埼玉データセンター", ["埼玉DC", "ST1"]),
]
SERVER_ROOMS = [f"サーバルーム{c}" for c in "ABCDEF"] + ["データホール1", "データホール2"]
COMMON_AREAS = [(1, "エントランス"), (1, "搬入口"), (1, "前室"), (2, "共用廊下"), (3, "共用廊下"), (2, "EVホール"),
                (4, "休憩室"), (-1, "電気室"), (-1, "機械室"), (2, "トイレ前の廊下"), (3, "トイレ前の廊下"), (5, "屋上出入口")]
DEPTS = ["インフラ運用部", "情報システム部", "基盤技術課", "ネットワーク運用グループ", "SREチーム", "システム管理課",
         "IT推進室", "運用保守部", "総務部", "データセンター運用課", "開発部", "セキュリティ統括室"]
LAMP_KINDS = ["直管LED 40形", "直管LED 20形", "直管蛍光灯 40形", "直管蛍光灯 20形", "LED電球(E26)", "LED電球(E17)",
              "ダウンライト用LED電球", "電球色LED電球", "コンパクト蛍光灯", "環形蛍光灯 30形"]
TIME_SLOTS = ["10:00〜12:00", "午前", "午後", "13:00〜15:00", "9:30〜", "終日", "15:00以降", "10:00", "14:00〜16:00", "時間指定なし"]
TIME_PHRASES = ["9時", "10時", "10時半", "11時", "13時", "14時", "14時半", "15時", "16時", "17時"]
TIME_NIGHT = ["22時", "23時", "23時半", "0時", "1時", "2時", "3時", "5時"]
BULB_NOTES = ["脚立が必要です。", "ラック上部の照明です。", "夜間でも構いません。", "前回と同じ型番です。", "入館手続きは済んでいます。",
              "立会いはできません。鍵は守衛室にあります。", "奥の列から順にお願いします。", "点灯しなくなった本数です。",
              "ちらつきも出ているので、予備を持ってきてもらえると助かります。"]
AC_REASONS = ["ラック増設に伴う発熱量の増加のため", "機器入替作業に合わせて", "省エネ対応のため", "夏季の室温上昇対策",
              "ホットスポット対策", "新規サーバの稼働開始に伴い", "冬季の運用見直し", "メンテナンス作業期間中の一時対応",
              "高負荷試験の実施のため", "特になし"]
DISCLAIMERS = [
    "※本メールは、宛先に記載された方のみを対象としています。誤ってお受け取りの場合は、送信者までご連絡の上、本メールを破棄してください。",
    "【ご注意】このメールには機密情報が含まれている可能性があります。お心当たりのない場合は、削除をお願いいたします。",
    "このメールおよび添付ファイルは、特定の個人または組織宛の機密情報です。許可なく複製・転送することを禁じます。",
]
ADDR_LINES = ["運用管理ご担当者様", "ファシリティ運用センター ご担当者様", "オペレーションセンター 御中", "運用デスク ご担当者様",
              "ビル管理ご担当者様", "ご担当者様"]
STYLES = ["formal", "standard", "terse", "casual", "verbose"]
STYLE_W = [0.22, 0.40, 0.14, 0.14, 0.10]
GREET = {
    "formal": ["いつも大変お世話になっております。", "平素より大変お世話になっております。", "お世話になっております。"],
    "standard": ["お世話になっております。"],
    "terse": ["", "", "お疲れ様です。"],
    "casual": ["お疲れ様です。", "お世話様です。", "こんにちは。"],
    "verbose": ["いつも大変お世話になっております。", "平素より大変お世話になっております。"],
}
CLOSING = {
    "formal": ["何卒よろしくお願い申し上げます。", "お手数をおかけしますが、よろしくお願いいたします。", "ご確認のほど、よろしくお願いいたします。"],
    "standard": ["よろしくお願いいたします。", "よろしくお願いします。"],
    "terse": ["よろしくお願いします。", "", "以上です。"],
    "casual": ["よろしくお願いします！", "よろしくです。", "お手数ですがお願いします。"],
    "verbose": ["お忙しいところ恐れ入りますが、何卒よろしくお願い申し上げます。",
                "ご不明な点がございましたら、お気軽にご連絡ください。何卒よろしくお願いいたします。"],
}
GLOBAL_EXTRAS = ["お忙しいところ恐れ入ります。", "急ぎではありませんが、ご確認をお願いします。", "詳細が必要でしたらご連絡ください。",
                 "可能であれば本日中にご回答いただけると助かります。", "担当者の電話番号は{phone}です。",
                 "念のため、{name2}にも共有しています。", "取り急ぎご連絡まで。", "状況が変わりましたら改めてご連絡します。"]
PREFACE = ["突然のご連絡で恐縮ですが、", "確認なのですが、", "お忙しいところすみません。", "先ほど現場で気づいたのですが、",
           "{date_past}にも一度連絡したのですが、", "念のためご連絡します。", "ご相談です。", "教えていただきたいことがあります。",
           "現場からの連絡です。", "いつもお世話になっております。早速ですが、", "メールで失礼します。", "お手すきの際で構いませんが、"]
AFTER = ["折り返しの連絡は不要です。", "対応が決まりましたら教えてください。", "詳細は電話でもご説明できます。",
         "他のテナントさんにも影響があるかもしれません。", "写真が必要でしたら送ります。", "担当者は{name2}です。",
         "現場には私が残っています。", "判断に迷う点があれば、遠慮なくお問い合わせください。", "念のため、同じ内容を電話でも連絡する予定です。"]
PARA = [("お願いします", ["お願いいたします", "お願いできますでしょうか", "お願いできますか", "お願いしたいです"]),
        ("確認をお願いします", ["見ていただけますか", "チェックしてください", "点検をお願いします"]),
        ("至急", ["急ぎで", "大至急"]),
        ("教えてください", ["ご教示ください", "教えていただけますか", "知りたいです"]),
        ("お手数ですが", ["恐れ入りますが", "申し訳ありませんが"]),
        ("できますか", ["可能でしょうか", "できるでしょうか"]),
        ("ありがとうございました", ["ありがとうございます", "感謝しています"]),
        ("ご確認ください", ["ご確認いただけますか", "確認をお願いします"])]


def decorate(core, ctx):
    """自由文の言い回しに揺れを足す(前置き・後置き・言い換え)。"""
    if rp(0.25):
        pre = rc(PREFACE)
        if not ("お手すき" in pre and ("至急" in core or "すぐ" in core)):
            core = pre.format(**ctx) + core
    if rp(0.25):
        core += rc(AFTER).format(**ctx)
    for a, bs in PARA:
        if a in core and rp(0.25):
            core = core.replace(a, rc(bs), 1)
    return core


HW_KANA = {"サーバルーム": "ｻｰﾊﾞﾙｰﾑ", "ケージ": "ｹｰｼﾞ", "ラック": "ﾗｯｸ", "エアコン": "ｴｱｺﾝ"}
WORD_ERRORS = [("空調", "空長"), ("管球", "官球"), ("温度", "音度"), ("依頼", "以来"), ("入館", "入間"), ("権限", "権原"),
               ("交換", "交歓"), ("お願いします", "お願いしす"), ("よろしくお願いします", "よろしくおねがいします"),
               ("お願いいたします", "お願い致しいたします"), ("設定", "設置")]

# ----------------------------------------------------------------------------
# 日時
# ----------------------------------------------------------------------------
DAYS = [START + dt.timedelta(days=i) for i in range((END - START).days + 1)]


def _day_w(d, flat=False):
    w = 1.0 if d.weekday() < 5 else (0.6 if flat else 0.12)
    if (d.month == 12 and d.day >= 29) or (d.month == 1 and d.day <= 3):
        w *= 0.25
    return w * (1 + 0.25 * (d - START).days / 365)


DAY_W = [_day_w(d) for d in DAYS]
DAY_W_FLAT = [_day_w(d, True) for d in DAYS]
HOUR_W = {7: 0.3, 8: 1.5, 9: 3.0, 10: 3.2, 11: 2.5, 12: 1.0, 13: 2.2, 14: 3.0, 15: 3.0, 16: 2.6, 17: 1.8, 18: 0.8, 19: 0.3}


def rand_ts(profile="biz"):
    d = wc(DAYS, DAY_W_FLAT if profile in ("night", "any") else DAY_W)
    if profile == "night":
        h = rc([22, 23, 0, 1, 2, 3, 4, 5]) if rp(0.6) else ri(6, 21)
    elif profile == "any":
        h = ri(0, 23) if rp(0.25) else wc(list(HOUR_W), list(HOUR_W.values()))
    else:
        h = ri(0, 23) if rp(0.05) else wc(list(HOUR_W), list(HOUR_W.values()))
    return dt.datetime(d.year, d.month, d.day, h, ri(0, 59), ri(0, 59))


def fmt_date(d, style):
    wd = WD[d.weekday()]
    return [f"{d.year}/{d.month}/{d.day}", f"{d.month}/{d.day}({wd})", f"{d.month}月{d.day}日({wd})",
            f"{d.year}年{d.month}月{d.day}日", f"{d.year}/{d.month:02d}/{d.day:02d}", f"{d.month}/{d.day}"][style]


def free_date(D, delta):
    d = D + dt.timedelta(days=delta)
    if delta == 1 and rp(0.6):
        return "明日"
    if delta == 2 and rp(0.6):
        return "明後日"
    return fmt_date(d, rc([1, 2, 5]))


def fmt_temp(t, style):
    return [f"{t}℃", f"{t}度", f"{t}.0℃"][style]


def fl_str(co, n):
    if n < 0:
        return "B1F" if co.floor_style == 0 else "地下1階"
    return f"{n}F" if co.floor_style == 0 else f"{n}階"


def place_full(co, floor_s, room, cage, with_cage):
    st = co.place_style
    s = [f"{floor_s} {room}", f"{floor_s}{room}", f"{room}（{floor_s}）"][st]
    if with_cage and cage:
        s += f" {cage}"
    return s


# ----------------------------------------------------------------------------
# 文字列ユーティリティ
# ----------------------------------------------------------------------------
def hard_wrap(text, width=38):
    out = []
    for line in text.split("\n"):
        while len(line) > width:
            cut = None
            for j in range(width, max(width - 12, 5), -1):
                if line[j - 1] in "、。）」 ":
                    cut = j
                    break
            if cut is None:
                cut = width
            out.append(line[:cut])
            line = line[cut:]
        out.append(line)
    return "\n".join(out)


def inject_typos(text, k=1):
    for _ in range(k):
        cands = [(a, b) for a, b in WORD_ERRORS if a in text]
        if cands and rp(0.5):
            a, b = rc(cands)
            text = text.replace(a, b, 1)
            continue
        idx = [i for i, c in enumerate(text) if ("ぁ" <= c <= "ん") or ("ァ" <= c <= "ン") or ("一" <= c <= "龥")]
        if len(idx) < 8:
            continue
        i = rc(idx[2:-2])
        op = rc(["swap", "drop", "dup"])
        if op == "swap" and i + 1 < len(text):
            text = text[:i] + text[i + 1] + text[i] + text[i + 2:]
        elif op == "drop":
            text = text[:i] + text[i + 1:]
        else:
            text = text[:i] + text[i] + text[i:]
    return text


def variant_text(s):
    if rp(0.5):
        s = s.replace("℃", rc(["度", "°C", "C"]))
    if rp(0.4):
        s = zen(s)
    for a, b in HW_KANA.items():
        if rp(0.25):
            s = s.replace(a, b)
    if rp(0.3):
        s = s.replace("お願いします。", "お願いしますー。")
    return s


def rand_fullname():
    (s, _), (g, _) = rc(SURNAMES), rc(GIVEN)
    return f"{s}{g}" if rp(0.5) else f"{s} {g}"


# ----------------------------------------------------------------------------
# 世界モデル: 会社・担当者
# ----------------------------------------------------------------------------
def make_sig(co, p, style):
    dept = "" if p.team else p.dept  # 担当チーム宛のアカウントは部署行を持たない
    if style == 0:
        return ""
    if style == 1:
        return f"{co.name} {dept}".strip() + f"\n{p.full}"
    if style == 2:
        line = "-" * 40
        who = f"{dept}　{p.full}" if dept else p.full
        return f"{line}\n{co.name}\n{who}\nTEL：{p.phone}　Mail：{p.email}\n{line}"
    if style == 3:
        line = "━" * 20
        rows = [line, co.name, dept, p.full, f"TEL {p.phone}", p.email, line]
        return "\n".join(x for x in rows if x)
    return f"{p.full}\n{co.short}\n{p.email}"


def make_person(co, used, team=False):
    p = NS()
    p.team = team
    if team:
        nm, local = rc(TEAM_NAMES)
        p.sur, p.full = nm, nm
    else:
        (s, sr), (g, gr) = rc(SURNAMES), rc(GIVEN)
        p.sur = s
        p.full = f"{s} {g}" if rp(0.7) else f"{s}{g}"
        local = rc([sr, f"{sr}.{gr[0]}", f"{gr}.{sr}", f"{sr[0]}.{sr}", f"{sr}{gr[0]}", f"{sr}_{gr}"])
    base, k = local, 2
    while local in used:
        local = f"{base}{k}"
        k += 1
    used.add(local)
    p.email = f"{local}@{co.domain}.example"
    p.dept = rc(DEPTS)
    p.phone = f"03-0000-{ri(1000, 9999)}"
    p.style = "standard" if (team and rp(0.5)) else wc(STYLES, STYLE_W)
    p.form_user = True if team else (rp(0.6) if p.style == "casual" else rp(0.92))
    p.weight = min(rng.paretovariate(1.6), 6) * (2.0 if team else 1.0)
    p.addr = rc(ADDR_LINES) if ((p.style in ("formal", "verbose") and rp(0.85)) or (p.style == "standard" and rp(0.3))) else ""
    p.greet = rc(GREET[p.style])
    mode = 1 if team else (wc([0, 1], [0.7, 0.3]) if p.style == "terse" else wc([0, 1, 2], [0.35, 0.45, 0.2]))
    if team:
        p.intro = f"{co.short} {p.sur}です。"
    else:
        p.intro = ["", f"{co.short}の{p.sur}です。", f"{co.name}の{p.full}です。"][mode]
    p.closing = rc(CLOSING[p.style])
    p.sep = "\n\n" if rp(0.7) else "\n"
    p.wrap = rp(0.08)
    p.wrap_w = rc([30, 36, 38, 40])
    p.zen = rp(0.08)
    p.disc = rp(0.85)
    sig_style = co.sig_style if (p.style not in ("terse", "casual") or rp(0.6)) else 0
    p.sig = make_sig(co, p, sig_style)
    return p


def make_company(defn, vendor=False):
    co = NS()
    co.name, co.short, co.domain = defn
    co.vendor = vendor
    co.facs = [(o, rc(al)) for (o, al) in rng.sample(FACILITIES, wc([1, 2, 3], [0.55, 0.35, 0.10]))]
    co.floor_style = rc([0, 1])
    co.place_style = wc([0, 1, 2], [0.5, 0.25, 0.25])
    co.date_style = wc([0, 1, 2, 3, 4, 5], [0.15, 0.2, 0.3, 0.1, 0.1, 0.15])
    co.temp_style = wc([0, 1, 2], [0.55, 0.35, 0.10])
    co.quote_style = rc([0, 1, 2])
    co.sig_style = rc([1, 2, 3, 4])
    co.disclaimer = rc(DISCLAIMERS) if rp(0.4) else ""
    co.d1 = wc([1, 2, 3, 4], [0.35, 0.25, 0.2, 0.2])
    co.d2 = co.d1 if rp(0.6) else rc([x for x in (1, 2, 3, 4) if x != co.d1])
    co.ver_date = (dt.date(2026, 3, 1) + dt.timedelta(days=ri(0, 200))) if rp(0.3) else None
    co.start = START if rp(0.8) else dt.date(2026, 2, 1) + dt.timedelta(days=ri(0, 200))
    co.weight = min(rng.paretovariate(1.6), 8) * (0.4 if vendor else 1.0)
    co.attend_default = rc(["要", "不要"])
    co.spaces = []
    for (o, a) in co.facs:
        for _ in range(ri(1, 2)):
            co.spaces.append(dict(fac=o, fac_s=a, floor=ri(2, 5), room=rc(SERVER_ROOMS), cage=f"ケージ{ri(101, 599)}"))
    used = set()
    co.people = []
    if rp(0.3):
        co.people.append(make_person(co, used, team=True))
    for _ in range(ri(3, 7)):
        co.people.append(make_person(co, used))
    if not any(q.form_user for q in co.people):
        co.people[0].form_user = True
    co.dialect_for = lambda ts, co=co: ((co.d2, 2) if (co.ver_date and ts.date() >= co.ver_date) else (co.d1, 1))
    return co


COS = []


def pick_sender(ts, need_form=False, vendor=None, prefer_free=False):
    cs = [c for c in COS if c.start <= ts.date() and (vendor is None or c.vendor == vendor)]
    co = wc(cs, [c.weight for c in cs])
    ps = [q for q in co.people if (q.form_user or not need_form)] or co.people
    ws = [q.weight * (3 if (prefer_free and not q.form_user) else 1) for q in ps]
    return co, wc(ps, ws)


def frame(co, p, core, extra=None, wrap_ok=True):
    greet = p.greet if rp(0.9) else rc(GREET[p.style])
    closing = p.closing if rp(0.9) else rc(CLOSING[p.style])
    head = "\n".join(x for x in (p.addr, greet, p.intro) if x)
    blocks = [b for b in (head, core, extra, closing) if b]
    body = p.sep.join(blocks)
    if p.wrap and wrap_ok:  # 古いメーラーの固定長折り返し。署名・免責文は折り返さない
        body = hard_wrap(body, p.wrap_w)
    if p.sig:
        body += "\n\n" + p.sig
    if co.disclaimer and p.disc:
        body += "\n\n" + co.disclaimer
    return body


def make_ctx(co, p, ts):
    D = ts.date()
    sp = rc(co.spaces)
    floor_s = fl_str(co, sp["floor"])
    room = sp["room"]
    t_from = ri(22, 26)
    t_to = t_from + rc([-3, -2, -1, 1, 2])
    ctx = dict(
        fac=sp["fac"], fac_s=sp["fac_s"], floor=floor_s, room=room,
        room2=rc([r for r in SERVER_ROOMS if r != room]), cage=sp["cage"],
        place=place_full(co, floor_s, room, sp["cage"], rp(0.5)), place_s=f"{floor_s} {room}",
        rack=f"ラック{rc('ABCDEFGH')}-{ri(1, 24):02d}",
        ac=rc([f"空調機No.{ri(1, 8)}", f"CRAC-{ri(1, 8)}", f"空調機{rc('ABCD')}号機"]),
        err=f"E{ri(10, 99)}", t2=ri(29, 35), t_from=t_from, t_to=t_to,
        time=rc(TIME_PHRASES), time_n=rc(TIME_NIGHT), date=free_date(D, ri(1, 12)),
        date_past=rc(["昨日", "一昨日", "先週の金曜日", "先週", "3日前", fmt_date(D - dt.timedelta(days=ri(2, 9)), 5)]),
        date_past_month=rc(["先月", "先月", f"{(D.month - 2) % 12 + 1}月"]),
        name2=rand_fullname(), dept=rc(DEPTS), card=f"IC-{ri(1000000, 9999999)}",
        n=ri(1, 6), n3=ri(2, 6), corp2=rc(VENDOR_DEFS)[0], phone=f"03-0000-{ri(1000, 9999)}",
        kw=rc([4, 5, 6, 8, 10, 12]), kind=rc(LAMP_KINDS),
    )
    ctx["eq"] = rc([f"サーバラック{ri(1, 3)}本", f"ネットワーク機器{ri(1, 4)}台", "ストレージ筐体", "UPS(据置型)",
                    f"段ボール{ri(3, 12)}箱分の機材", f"サーバ{ri(2, 8)}台"])
    return ctx


def mk(ts, subject, sender, body, label, **kw):
    r = dict(uid=next(UID), ts=ts, subject=subject, sender=sender, body=body, label=label, difficulty="normal",
             ctype="", subtype="", secondary="", note="", meta=None, ref=None, tmpl="")
    r.update(kw)
    return r


CTYPES = {
    "C01": "定型依頼に別件が追記された混在メール", "C02": "取消・訂正・日程変更(元メール引用つき返信)",
    "C03": "自然文の管球交換依頼(定型外)", "C04": "自然文の空調温度変更依頼(定型外)",
    "C05": "空調・温度の語彙を含む問い合わせ(質問・苦情・故障)", "C06": "照明・管球の語彙を含む問い合わせ",
    "C07": "定型風フォームだが別要件(IC・入館・搬入)", "C08": "件名と本文の不一致/件名なし・汎用件名",
    "C09": "極端に短く判断不能", "C10": "転送・長い引用つきの相談/確認",
    "C11": "対象外ノイズ(自動返信・営業・配信エラー・不審メール)", "C12": "長文で要件が後半・他カテゴリ語彙が混在",
    "C13": "誤字・表記ゆれが多い", "C14": "複数件まとめ(同種複数/異種混在)",
    "C15": "至急・緊急表記つきの定型", "C16": "お礼・完了確認・進捗確認の返信(定型件名)",
    "C17": "近接する別要件(湿度・風量・非常灯など)",
    "C18": "否定・仮定・条件つきの言及(現時点では依頼ではない)",
}


def chal(rec, code, note="", label=None, secondary=""):
    rec["difficulty"] = "challenging"
    rec["ctype"] = f"{code}:{CTYPES[code]}"
    if not rec["tmpl"]:
        rec["tmpl"] = code
    if label:
        rec["label"] = label
    rec["secondary"] = secondary
    rec["note"] = note
    return rec


# ----------------------------------------------------------------------------
# 定型書式(取引先ごとの方言D1〜D4と改定v1/v2)
# ----------------------------------------------------------------------------
LABELS = {
    1: dict(fac="施設名", place="設置場所", kind="管球種別", n="交換本数", when="希望日時", who="依頼者", tel="連絡先",
            attend="立会い", urgency="緊急度", note="備考", area="対象エリア", t_from="現在の設定温度",
            t_to="変更後の設定温度", reason="変更理由", period="変更期間"),
    2: dict(fac="施設", place="場所", kind="種類", n="本数", when="希望日", who="依頼者", tel="TEL", attend="立会",
            urgency="緊急度", note="備考", area="エリア", t_from="現状", t_to="変更後", reason="理由", period="期間"),
    3: dict(fac="施設", place="場所", kind="管球", n="本数", when="希望日", who="依頼者", tel="連絡先", attend="立会い",
            urgency="緊急度", note="備考", area="対象", t_from="現在", t_to="変更後", reason="理由", period="期間"),
    4: dict(fac="対象施設", place="対象箇所", kind="使用管球", n="数量", when="希望日時", who="依頼元", tel="連絡先",
            attend="立会", urgency="優先度", note="備考", area="対象エリア", t_from="現行設定", t_to="変更後設定",
            reason="変更理由", period="適用期間"),
}


def render_form(co, p, ts, d, tag, title, pairs, fac_s, place_s, extra=None, urgent=False, subject=None):
    if d == 1:
        subj = f"【{tag}】{fac_s} {place_s}"
        lines = [f"下記のとおり、{title}をお願いいたします。", ""] + [f"【{k}】{v}" for k, v in pairs]
    elif d == 2:
        subj = f"{title}のお願い（{fac_s}）"
        lines = [f"■{tag}■", ""] + [f"{k}：{v}" for k, v in pairs]
    elif d == 3:
        subj = f"{fac_s} {tag} {co.short}"
        lines = [f"{title}をお願いします。"] + [f"・{k} … {v}" for k, v in pairs]
    else:
        subj = f"作業依頼 {fac_s} {ts.month}/{ts.day}"
        lines = ["作業依頼票", f"依頼日：{ts.year}/{ts.month}/{ts.day}", f"作業種別：{title}"] + [f"{k}：{v}" for k, v in pairs]
    if urgent:
        subj = "【至急】" + subj
    core = "\n".join(lines)
    if p.zen:
        core = zen(core)
    body = frame(co, p, core, extra, wrap_ok=False)
    return (subject if subject is not None else subj), body


def _extra(extra, ctx):
    if callable(extra):
        return extra(ctx)
    return extra


def build_bulb(ts=None, urgent=False, extra=None, subject=None):
    ts = ts or rand_ts("biz")
    co, p = pick_sender(ts, need_form=True, vendor=False)
    ctx = make_ctx(co, p, ts)
    d, v = co.dialect_for(ts)
    L = LABELS[d]
    if rp(0.3):
        cf, ca = rc(COMMON_AREAS)
        place = f"{fl_str(co, cf)} {ca}"
        place_s = place
    else:
        place, place_s = ctx["place"], ctx["place_s"]
    D = ts.date()
    n = wc([1, 2, 3, 4, 5, 6, 8], [30, 28, 14, 10, 6, 6, 3])
    when = f"{fmt_date(D + dt.timedelta(days=ri(2, 14)), co.date_style)} {rc(TIME_SLOTS)}"
    note = rc(BULB_NOTES) if rp(0.45) else ""
    if urgent and v == 1:
        note = (note + " " if note else "") + "至急対応をお願いします。"
    pairs = [(L["fac"], ctx["fac"]), (L["place"], place), (L["kind"], ctx["kind"]), (L["n"], f"{n}本"),
             (L["when"], when), (L["who"], f"{co.name} {p.full}")]
    if v == 1 and d in (1, 4):
        pairs.append((L["tel"], p.phone))
    if v == 2:
        pairs += [(L["attend"], co.attend_default),
                  (L["urgency"], "至急" if urgent else rc(["通常", "通常", "通常", "やや急ぎ"]))]
    if note:
        pairs.append((L["note"], note))
    subj, body = render_form(co, p, ts, d, "管球交換依頼", "管球交換", pairs, ctx["fac_s"], place_s,
                             extra=_extra(extra, ctx), urgent=urgent, subject=subject)
    return mk(ts, subj, p.email, body, L_BULB, subtype=f"定型D{d}v{v}", tmpl=f"定型D{d}v{v}",
              meta=dict(kind="bulb", co=co, p=p, n=n, d=d))


def build_ac(ts=None, urgent=False, extra=None, subject=None):
    ts = ts or rand_ts("biz")
    co, p = pick_sender(ts, need_form=True, vendor=False)
    ctx = make_ctx(co, p, ts)
    d, v = co.dialect_for(ts)
    L = LABELS[d]
    D = ts.date()
    area = ctx["room"] + (" " + ctx["cage"] if rp(0.3) else "")
    when = f"{fmt_date(D + dt.timedelta(days=ri(1, 14)), co.date_style)} {rc(TIME_SLOTS)}"
    reason = "ホットスポットが発生したため、緊急で対応をお願いします" if (urgent and rp(0.5)) else rc(AC_REASONS)
    period = rc(["恒久", "恒久", "一時的(1週間)", "未定",
                 f"{fmt_date(D + dt.timedelta(days=ri(15, 40)), co.date_style)}まで"])
    pairs = [(L["fac"], ctx["fac"]), (L["area"], area), (L["t_from"], fmt_temp(ctx["t_from"], co.temp_style)),
             (L["t_to"], fmt_temp(ctx["t_to"], co.temp_style)), (L["when"], when), (L["reason"], reason),
             (L["who"], f"{co.name} {p.full}")]
    if v == 2:
        pairs.append((L["period"], period))
        pairs.append((L["urgency"], "至急" if urgent else "通常"))
    subj, body = render_form(co, p, ts, d, "空調温度変更依頼", "空調温度変更", pairs, ctx["fac_s"], ctx["room"],
                             extra=_extra(extra, ctx), urgent=urgent, subject=subject)
    return mk(ts, subj, p.email, body, L_AC, subtype=f"定型D{d}v{v}", tmpl=f"定型D{d}v{v}",
              meta=dict(kind="ac", co=co, p=p, t_to=ctx["t_to"], d=d))


# ----------------------------------------------------------------------------
# 問い合わせの場面(自由文)
# ----------------------------------------------------------------------------
SC = []


def sc(key, jp, weight, subjects, bodies, extras=(), profile="any", vb=0.0):
    SC.append(NS(key=key, jp=jp, weight=weight, subjects=subjects, bodies=bodies, extras=list(extras),
                 profile=profile, vb=vb))


sc("ac_fault", "空調機の故障・異常", 6,
   ["空調機の異常について", "{room}の空調が止まっています", "空調機のエラー表示について", "空調機から異音がします",
    "{room} 室温上昇の件", "空調からの水漏れについて", "室温が下がりません", "{room}の空調について"],
   ["{room}の空調機({ac})にエラー表示({err})が出ています。運転は続いているようですが、念のため確認をお願いできますでしょうか。",
    "本日朝から{room}の室温が普段より高く、ラック前面で{t2}℃近くあります。空調機が正常に動いているか確認していただけますか。",
    "{room}の空調機から「ガタガタ」という異音がしています。昨日までは問題なかったのですが、急に大きくなりました。",
    "{ac}の下に水たまりができています。空調機からの漏水かもしれません。床に養生はしましたが、至急点検をお願いします。",
    "空調の吹き出しが弱くなっている気がします。フィルターの汚れでしょうか。一度見ていただけると助かります。",
    "{room}のラック温度アラートが{time}頃から断続的に出ています。空調側の異常ではないか、確認をお願いします。"],
   ["写真を添付します。", "他のラックでは問題ありません。", "ログは取得済みです。", "昨日の夜から続いています。",
    "念のため連絡しました。", "サービスへの影響は今のところありません。"])
sc("light_electric", "照明・電気設備の不具合", 3,
   ["{floor}の照明が点きません", "共用廊下の照明について", "センサー照明が反応しません", "非常灯が点灯したままです",
    "{room}の照明が全て消えました"],
   ["{floor}の共用廊下の照明が、先ほどから一斉に消えています。ブレーカーが落ちたのかもしれません。確認をお願いします。",
    "{room}の入口のセンサー式の照明が反応しなくなりました。手動のスイッチでは点灯します。",
    "{floor}の非常灯が点灯したままになっています。停電などはなかったと思うのですが、状態を見ていただけますか。",
    "{room}の照明のスイッチを入れても点灯しません。昨日までは問題なく使えていました。",
    "ケージ内の照明スイッチから「ジー」という音がします。焦げ臭いにおいはありませんが、念のためご確認ください。"])
sc("door_lock", "扉・施錠・カードリーダーの不具合", 3,
   ["扉の施錠不良について", "カードリーダーが反応しません", "{cage}の鍵について", "自動ドアの不具合",
    "{room}の入口扉が閉まりません"],
   ["{room}の入口扉が最後まで閉まらず、オートロックがかかりません。セキュリティ上心配なので確認をお願いします。",
    "{floor}のカードリーダーにICカードをかざしても、赤ランプが点灯するだけで開錠されません。他のメンバーのカードでも同じです。",
    "{cage}の扉の鍵が回りにくくなっており、本日は施錠できませんでした。守衛室にも状況は伝えています。",
    "エントランスの自動ドアが途中で止まったり、開閉が遅かったりします。{date_past}あたりから気になっています。",
    "搬入口の扉のドアクローザーが外れかけています。このままだと扉が勢いよく閉まって危ないです。"])
sc("water_leak", "漏水・結露", 2,
   ["漏水の疑いがあります", "天井から水滴が落ちています", "結露について", "床が濡れています", "{room}の水濡れ"],
   ["{room}の天井から水滴が落ちています。ラックには直接かかっていませんが、すぐに確認をお願いします。",
    "{floor}の廊下の床が濡れています。原因はわかりません。滑りやすいので注意喚起をお願いします。",
    "冷たい配管に結露が出ていて、下のケーブルラダーに水が垂れています。毎年この時期になるのですが、対策はありますか。",
    "{room}の壁際にシミのようなものが広がってきています。上階からの漏水かもしれません。"])
sc("building_damage", "建物の破損・修繕", 3,
   ["床パネルの破損について", "壁の傷について", "天井材のはがれ", "搬入時の破損のご報告", "ガラスにひびが入っています"],
   ["{date_past}の搬入作業中に、台車で{floor}通路のフロアパネルを一枚割ってしまいました。大変申し訳ありません。修繕の手配をお願いできますでしょうか。",
    "{floor}の廊下の壁紙が広い範囲で剥がれています。見た目の問題だけでなく、中が湿っていないか心配です。",
    "{room}の天井材が一部たわんでいます。落下するかもしれないので、確認をお願いします。",
    "エントランスのガラス扉の下部にひびが入っているのを見つけました。いつからなのかは分かりません。",
    "{room}の床タイルが数枚浮いていて、つまずきそうになりました。補修をお願いします。",
    "駐車場の車止めが一つ折れています。接触事故があったのかもしれません。"])
sc("power_ups", "電源・ブレーカー・UPS", 3,
   ["ブレーカーが落ちました", "UPSのアラームについて", "コンセントの不具合", "電源が入りません", "{rack}の電源について"],
   ["{rack}の電源ブレーカーが{time}頃に落ちました。再投入すると復旧しましたが、原因が分かりません。ラック側の負荷は定格内です。",
    "{room}のUPSから警報音が鳴っています。表示は「バッテリー警告」になっています。至急見ていただきたいです。",
    "ケージ内のコンセントが緩くなっていて、プラグがすぐ抜けてしまいます。壁側の問題ではないでしょうか。",
    "{room}の分電盤付近から「ジー」という音が聞こえます。念のためご確認をお願いします。",
    "ラックの電源供給が片系統だけ途切れました。ビル側の給電に問題がないか、確認をお願いします。"])
sc("fire_alarm", "火災報知・警報", 1.5,
   ["火災報知器の警報について", "感知器のランプが点滅", "非常ベルが鳴りました", "誤報でしょうか"],
   ["{time}頃に{floor}で非常ベルが鳴りました。火災はなく、すぐに止まりましたが、誤作動の原因を教えてください。",
    "{room}の天井の感知器のランプが赤く点滅しています。異常がないか確認をお願いします。",
    "作業中に粉じんが出たため、感知器が反応してしまったかもしれません。ご迷惑をおかけしました。復旧の手順を教えてください。"])
sc("restroom", "トイレ・水回り・共用部", 2.5,
   ["{floor}トイレの件", "給湯室の蛇口について", "共用部の設備不具合", "手洗いの水が止まりません", "トイレが詰まっています"],
   ["{floor}のトイレの水が止まらず、流れ続けています。至急見ていただけますか。",
    "給湯室の蛇口から水漏れしています。パッキンの交換が必要かもしれません。",
    "{floor}の共用トイレの個室の鍵が壊れています。利用者から連絡がありました。",
    "手洗いのセンサー水栓が反応しません。", "{floor}のトイレのハンドドライヤーが動きません。"])
sc("elevator_dock", "エレベーター・搬入口設備", 2,
   ["荷物用エレベーターが動きません", "エレベーターの停止について", "搬入口シャッターの不具合", "エレベーターの異音"],
   ["荷物用エレベーターが{floor}で止まったまま動きません。ドアは開きますが、ボタンを押しても反応がありません。",
    "{date}に機器の搬入を予定しているのですが、搬入口のシャッターが半分までしか開かない状況です。事前に直していただけますか。",
    "エレベーターに乗っていると、{floor}の手前でガタンと揺れて一瞬止まります。点検をお願いしたいです。"])
sc("odor_noise", "異臭・騒音・害虫", 1.5,
   ["異臭がします", "騒音について", "害虫の件", "においの確認"],
   ["{room}付近で、ゴムが焦げたようなにおいがします。機器からではなさそうです。確認をお願いします。",
    "隣の区画で{date_past}から工事のような音が続いています。作業の予定があるのでしたら教えてください。",
    "{floor}の廊下でゴキブリを見かけました。定期的な駆除はされていますか。",
    "{room}のにおいが気になります。下水のにおいのようです。"])
sc("ic_add", "ICカード発行・権限追加", 6,
   ["ICカード発行のお願い", "入館権限の追加について", "入館権限追加のお願い", "新規担当者の入館カードについて",
    "{fac_s} 入館ICカードの件"],
   ["新しく担当になった{name2}さんの入館ICカードを発行し、{room}への入室権限を付与していただきたいです。初回の入館は{date}を予定しています。",
    "下記の者について、入館権限の追加をお願いします。\n\n氏名：{name2}\n所属：{dept}\n希望エリア：{room}\n有効期間：{date}から1年間",
    "{date}付で{dept}に{name2}が配属されます。ICカードの新規発行と、{cage}への入室権限の付与をお願いできますでしょうか。顔写真は別途お送りします。",
    "当社の{name2}に、{fac_s}の{room}の入退室権限を追加してください。カードは既に持っています(カード番号：{card})。",
    "来月から常駐する委託先のメンバー{n3}名分の入館カードを発行したいです。手続きに必要な書類を教えてください。"])
sc("ic_delete", "ICカード権限削除・停止", 4,
   ["入館権限の削除について", "退職者のICカード停止", "ICカード権限削除のお願い", "異動に伴う権限変更"],
   ["{name2}が{date}付で退職するため、入館ICカードの権限を削除してください。カードは回収済みです。",
    "{name2}は異動のため、{fac_s}への入館が不要になりました。権限の削除をお願いします。",
    "契約終了に伴い、委託先の{name2}さんのカード(番号：{card})の無効化をお願いします。",
    "下記の者の入館権限を{date}をもって削除してください。\n氏名：{name2}\n所属：{dept}"])
sc("ic_lost", "ICカード紛失・再発行", 3,
   ["ICカードを紛失しました", "入館カードの再発行について", "カード紛失のご連絡", "ICカードが読み取れません"],
   ["{date_past}から入館カードが見当たらず、紛失したと思われます。悪用されないよう、至急カードを停止してください。再発行の手続きも教えてください。",
    "ICカードが割れてしまい、読み取れなくなりました。再発行をお願いします。カード番号は{card}です。",
    "カードを社内で落としたようです。{fac_s}の外では使っていません。念のため停止をお願いします。"])
sc("ic_change", "ICカード権限変更・期限延長", 2,
   ["入館権限の変更について", "カードの有効期限延長のお願い", "入室エリアの追加について"],
   ["{name2}のカードの有効期限が{date}までとなっています。契約更新に合わせて1年延長をお願いします。",
    "これまで{room}のみだった権限に、{room2}も追加してください。対象者は{name2}です。",
    "{name2}さんの権限を、夜間・休日も入館できる内容に変更できますか。条件があれば教えてください。"])
sc("worker_entry", "作業員の入館連絡・事前登録", 5,
   ["{date} 作業員入館のご連絡", "入館者事前登録のお願い", "明日の入館予定について", "工事業者入館のご連絡", "入館者リスト送付"],
   ["{date}の{time}頃に、作業員{n3}名が{room}に入館します。作業は機器の入替で、{eq}を搬入予定です。入館者リストを添付します。",
    "明日、{corp2}の{n3}名が{fac_s}に入館します。氏名は添付のリストのとおりです。事前登録をお願いします。",
    "{date}に当社委託先の保守員が定期点検で入館します。立会いは当社の{name2}が行います。入館証の準備をお願いします。",
    "{date}は{room}でラックの設置作業を行います。作業員は{n3}名、作業時間は{time}から夕方までの予定です。"],
   vb=0.5)
sc("emergency_entry", "緊急入館・時間外入館", 4,
   ["【緊急】入館のお願い", "障害対応のための緊急入館", "今から入館します", "夜間入館について", "緊急入館の申請"],
   ["サーバに障害が発生したため、これから現地で対応します。事前申請ができておらず申し訳ありません。担当は{name2}、同行者が1名で、{time_n}頃に到着します。",
    "{room}の機器でハードウェア障害が出ているため、本日夜間に緊急入館したいです。担当者は{name2}、到着予定は{time_n}頃です。入館処理をお願いします。",
    "至急です。ストレージの障害対応で、30分後に{fac_s}へ入ります。事前登録のない同行者が1名います。入館可能でしょうか。",
    "休日ですが、{date}の{time_n}頃に緊急で入館する必要があります。ケージ内の機器交換が目的です。お手数ですが、守衛室へ連絡をお願いします。"],
   profile="night")
sc("delivery_move", "機器の搬入出・台車・EV予約", 5,
   ["機器搬入のご連絡", "搬入の事前連絡", "台車の貸出について", "ラック搬出の件", "搬入口の利用について", "荷物の受け取り"],
   ["{date}の{time}頃に、{eq}を{fac_s}の搬入口に搬入します。エレベーターの使用予約をお願いできますか。",
    "機器の入れ替えに伴い、旧機器を{date}に搬出したいです。搬出時の手続きと、台車の貸出が可能か教えてください。",
    "{date}に宅配業者からラック{n}本分の資材が届く予定です。受け取りと{room}への運び込みは当社で行います。搬入口の使用許可をお願いします。",
    "ラックの搬入について、搬入可能な時間帯を教えてください。夜間の方がありがたいです。"])
sc("tour", "見学・内覧・立入りの相談", 2,
   ["見学のお願い", "内覧について", "施設見学の可否", "お客様の見学のご相談"],
   ["弊社のお客様に{fac}を見ていただきたく、{date}あたりで{n3}名ほど見学できる日はありますか。",
    "監査対応で、{room}の様子を外部の方に確認していただく予定があります。立入りの可否と必要な手続きを教えてください。",
    "新入社員の研修で、施設内を案内していただくことは可能でしょうか。"])
sc("log_request", "入退館履歴の開示依頼", 1,
   ["入退館履歴の開示について", "入退室ログのご提供のお願い", "監査用ログの件"],
   ["監査対応のため、直近1か月分の弊社担当者の入退室履歴を提供していただけますか。",
    "{cage}の入退室記録を、直近3か月分いただきたいです。提供形式と申請方法を教えてください。"])
sc("rules", "利用ルールの確認", 4,
   ["持ち込みのルールについて", "施設利用に関する確認", "撮影について", "ラック付近での作業について", "確認させてください"],
   ["ケージ内に段ボールを一時的に置いても問題ありませんか。火災対策上の決まりがあれば教えてください。",
    "{room}内での写真撮影は可能でしょうか。監査資料に使いたいです。",
    "モバイルバッテリーなどの私物は持ち込み禁止でしょうか。",
    "共用部での飲食に関するルールを教えてください。",
    "委託先の方がケージ内で作業する場合、事前に何を提出すればよいでしょうか。最新の手順書があれば送ってください。",
    "{room}に脚立を持ち込んでもよいですか。サイズの制限があれば知りたいです。"])
sc("hours_contact", "営業時間・連絡先の確認", 2.5,
   ["営業時間の確認", "緊急連絡先について", "窓口の連絡先を教えてください", "夜間の連絡方法"],
   ["夜間・休日の連絡先電話番号が分からなくなりました。再度教えてください。",
    "年末年始のオペレーションセンターの対応時間を教えてください。",
    "緊急連絡先の一覧を最新版で送っていただけますか。",
    "守衛室の直通番号はありますか。入館時に困ったので確認したいです。"])
sc("billing", "請求・契約・見積", 3,
   ["請求書について", "ご請求の内容確認", "契約内容の確認", "ラック増設の相談", "見積のお願い", "請求書の宛名変更"],
   ["{date_past_month}分の請求書に、身に覚えのない作業費用が含まれています。内訳を教えていただけますか。",
    "請求書の宛名を{dept}宛に変更したいです。手続きを教えてください。",
    "来期にラックを{n}本追加したいと考えています。見積と納期の目安を教えてください。",
    "契約更新の時期について確認したいです。担当の方に連絡いただきたいです。",
    "電気料金の按分方法について質問です。メーターの値はどこで確認できますか。"])
sc("maintenance_q", "計画停電・点検の案内への質問", 2.5,
   ["計画停電について", "メンテナンス作業のご案内の件", "点検作業の影響について", "作業予定の確認"],
   ["来週の電気設備点検のご案内を拝見しました。点検中、当社ラックの給電は継続されると理解してよいでしょうか。",
    "{date}の停電作業の時間帯と、影響範囲を教えてください。{room}も対象でしょうか。",
    "点検の日程が{date}から変更になったと聞きましたが、最新の予定を教えてください。",
    "消防点検の立会いは必要でしょうか。必要な場合の人数も知りたいです。"])
sc("progress", "過去の連絡の進捗確認", 3,
   ["その後の状況について", "先日の件の進捗確認", "ご連絡いただいた件", "漏水の件、その後いかがでしょうか", "対応状況の確認"],
   ["先週ご連絡した漏水の件、その後の状況はいかがでしょうか。まだ床が濡れる日があります。",
    "{date_past}に報告した扉の不具合ですが、修理の予定日は決まりましたか。",
    "先日の点検結果の報告書を、まだ受け取っていないようです。送付状況を確認してください。",
    "ご連絡した件について、その後進展があれば教えてください。"])
sc("complaint", "苦情・クレーム", 1.5,
   ["対応について", "ご連絡の遅れについて", "苦情のご連絡", "対応品質の件"],
   ["{date_past}の件で、折り返しの連絡が丸一日ありませんでした。緊急度が高いと伝えていたはずですが、どういうことでしょうか。",
    "入館時の手続きに毎回時間がかかりすぎています。事前に申請しているのに、確認が取れていないと言われます。改善をお願いします。",
    "守衛室の対応について、{date_past}の夜間に失礼な言い方をされたと担当者から報告がありました。確認をお願いします。"])
sc("contact_change", "担当者・連絡先の変更連絡", 3,
   ["連絡先変更のご連絡", "担当者変更について", "通知先メールアドレスの変更", "緊急連絡先の更新"],
   ["{date}付で担当者が{name2}に変わります。今後の連絡は{name2}宛にお願いします。",
    "緊急連絡先の電話番号が変わりました。新しい番号は{phone}です。登録の更新をお願いします。",
    "お知らせメールの宛先に、新たに{name2}を追加してください。",
    "当社の組織変更により、窓口が{dept}になります。"])
sc("supplies", "備品貸出・清掃・ゴミ", 3,
   ["備品貸出のお願い", "清掃の依頼", "ゴミ処理について", "段ボールの回収", "脚立の貸出"],
   ["{date}に使いたいので、脚立と養生シートを貸してもらえますか。",
    "搬入で出た段ボールが{n}箱分あります。回収の手配をお願いしたいです。",
    "{room}前の通路にほこりがたまっています。清掃のスケジュールを教えてください。",
    "機器の梱包材の処分方法を教えてください。有料でも構いません。"])
sc("vendor_work", "業者作業の連絡・完了報告", 3,
   ["作業のご連絡", "{date} 作業予定について", "作業完了のご報告", "ケーブル敷設作業の件"],
   ["{date}に{corp2}がケーブル敷設作業を行います。作業時間は{time}からで、{room}内の作業になります。",
    "本日の作業が完了しましたので、ご報告します。ラックの設置と配線を行い、異常はありません。",
    "作業が予定より長引いており、退館が{time}頃になりそうです。守衛室にお伝えください。"],
   vb=0.5)
sc("disaster", "地震・台風・停電時の確認", 1,
   ["地震後の施設状況について", "台風接近時の対応", "停電が発生しましたか"],
   ["先ほどの地震で、{fac_s}に被害はありましたか。当社機器の状況を確認したいので、入館は可能か教えてください。",
    "台風が近づいていますが、{date}の入館や搬入は予定どおり可能でしょうか。",
    "先ほど一瞬照明が暗くなりました。停電や電圧低下があったのか教えてください。"])
sc("survey_docs", "訓練・アンケート・書類提出", 2,
   ["避難訓練の出欠について", "アンケートの回答", "書類提出のご連絡", "防災訓練のご案内について"],
   ["避難訓練には当社から{n3}名が参加する予定です。集合場所を教えてください。",
    "アンケートに回答しました。ご確認をお願いします。", "緊急連絡網の更新版を提出します。ご確認ください。"])
sc("parking_parcel", "駐車場・宅配・郵便物", 2,
   ["駐車場の利用について", "荷物の預かりについて", "宅配便の受取", "来客用駐車場の件"],
   ["{date}に来客が{n3}台で来るのですが、来客用の駐車場は使えますか。",
    "当社宛ての宅配便が届いていないか、確認していただけますか。送り状番号は後ほどお送りします。",
    "搬入のトラックが2トン車ですが、駐車できるスペースはありますか。"])
sc("ac_light_general", "空調・照明に関する一般質問", 2,
   ["設備に関する質問", "空調の運用について", "照明について確認", "冷却能力について"],
   ["{room}の標準的な設定温度は何度に決まっていますか。運用基準を教えてください。",
    "ラックを{n}本追加した場合、空調の冷却能力に余裕があるかを知りたいです。",
    "{room}の照明は人感センサーで自動点灯・消灯するのでしょうか。常時点灯にしたいのですが、できるか教えてください。",
    "冬季の空調運転は、夏季と同じ設定のままでしょうか。"])
sc("expansion", "設備増強・電力追加の相談", 2,
   ["設備増強の相談", "電力追加の相談", "新規機器設置の件"],
   ["{room}に高密度のサーバを設置する予定です。1ラックあたり{kw}kWになります。電力と冷却の面で問題がないか、事前に相談させてください。",
    "契約電力を{kw}kW分増やしたいです。手続きと工期を教えてください。"])
sc("thanks_fyi", "お礼・共有", 1.5,
   ["ありがとうございました", "ご連絡", "お礼", "情報共有"],
   ["先日の対応、迅速にありがとうございました。助かりました。", "ご連絡ありがとうございます。内容を確認しました。",
    "FYIです。当社内で入館ルールを周知しました。特に対応は不要です。"])
SC_W = [s.weight for s in SC]
SC_BY_KEY = {s.key: s for s in SC}


def gen_free(sc_, ts=None, noise=0):
    ts = ts or rand_ts(sc_.profile)
    vendor = True if (sc_.vb and rp(sc_.vb)) else None
    co, p = pick_sender(ts, vendor=vendor)
    ctx = make_ctx(co, p, ts)
    subj = rc(sc_.subjects).format(**ctx)
    bi = rng.randrange(len(sc_.bodies))
    core = sc_.bodies[bi].format(**ctx)
    if sc_.extras and rp(0.45):
        core += rc(sc_.extras)
    if rp(0.25):
        core += rc(GLOBAL_EXTRAS).format(**ctx)
    core = decorate(core, ctx)
    if noise:
        core = inject_typos(core, noise)
    elif rp(0.05):
        core = inject_typos(core, 1)
    if rp(0.12):
        subj = f"【{co.short}】{subj}"
    body = frame(co, p, core)
    return mk(ts, subj, p.email, body, L_INQ, subtype=sc_.jp, tmpl=f"{sc_.key}#{bi}", meta=dict(co=co, p=p, ctx=ctx))


def gen_custom(subjects, bodies, label, subtype, noise=0, prefer_free=True, composer=None):
    ts = rand_ts("biz")
    co, p = pick_sender(ts, vendor=False, prefer_free=prefer_free)
    ctx = make_ctx(co, p, ts)
    if composer:
        subj, core = composer(ctx)
        tmpl = "合成"
    else:
        subj = rc(subjects).format(**ctx)
        bi = rng.randrange(len(bodies))
        core = bodies[bi].format(**ctx)
        tmpl = subjects[0] if len(bodies) == 1 else f"body#{bi}"
    if rp(0.25):
        core += rc(GLOBAL_EXTRAS).format(**ctx)
    core = decorate(core, ctx)
    if noise:
        core = inject_typos(core, noise)
    if rp(0.1):
        subj = f"【{co.short}】{subj}"
    body = frame(co, p, core)
    return mk(ts, subj, p.email, body, label, subtype=subtype, tmpl=tmpl, meta=dict(co=co, p=p, ctx=ctx))


# ----------------------------------------------------------------------------
# 難問(challenging)
# ----------------------------------------------------------------------------
def quote_block(rec, style):
    m = rec["meta"]
    p, sent, body = m["p"], rec["ts"], rec["body"]
    if style == 0:
        return "\n".join(["-----Original Message-----", f"From: {p.full} <{rec['sender']}>",
                          f"Sent: {sent:%Y/%m/%d %H:%M}", f"To: {CENTER_ADDR}", f"Subject: {rec['subject']}", "", body])
    if style == 1:
        hdr = ["________________________________", f"差出人: {p.full} <{rec['sender']}>",
               f"送信日時: {sent.year}年{sent.month}月{sent.day}日 {sent:%H:%M}", f"宛先: {CENTER_ADDR}",
               f"件名: {rec['subject']}", ""]
        return "\n".join(hdr) + body
    head = f"{sent.year}年{sent.month}月{sent.day}日({WD[sent.weekday()]}) {sent:%H:%M} {p.full} <{rec['sender']}>:"
    return head + "\n" + "\n".join("> " + ln for ln in body.split("\n"))


C01_EXTRA = [
    "なお、別件ですが、来週入館予定の{name2}さんのICカードの権限追加もお願いします。",
    "あわせて、先日お伝えした{room}の水漏れの件について、その後の状況を教えてください。",
    "それと、請求書の送付先を{dept}に変更したいので、手続きを教えてください。",
    "また、搬入予定日が{date}に変わりそうです。台車の貸出は可能でしょうか。",
    "ところで、{room}の扉の鍵の調子が悪いので、こちらも見ていただけると助かります。",
    "ちなみに、年末年始の対応時間を教えてください。",
    "別件で恐縮ですが、{floor}のトイレの水が止まりません。",
    "追伸：緊急連絡先を{name2}に変更したいです。",
    "あと、{floor}の非常ベルの試験日を教えてください。",
    "なお、入館者が{n3}名増えるので、事前登録もお願いします。",
    "ちなみに、搬入口の利用時間帯も確認させてください。",
    "それから、先日の請求書の内容について質問があります。",
    "ところで、{room}の換気について相談したいことがあります。",
    "あわせて、来月の見学の件も調整させてください。",
]


def gen_c01(kind):
    ex = lambda ctx: rc(C01_EXTRA).format(**ctx)
    rec = build_bulb(extra=ex) if kind == "bulb" else build_ac(extra=ex)
    sec = L_BULB if kind == "bulb" else L_AC
    return chal(rec, "C01", f"定型の{sec}依頼に別件が追記。定型だけを自動処理すると別件を見落とす", label=L_INQ, secondary=sec)


def gen_c02(pool):
    R0 = rc(pool)
    ts = R0["ts"] + dt.timedelta(minutes=ri(10, 60 * 36))
    m = R0["meta"]
    co = m["co"]
    p = m["p"] if rp(0.8) else wc(co.people, [q.weight for q in co.people])
    mode = wc(["cancel", "date", "value", "dup"], [0.4, 0.25, 0.27, 0.08])
    if mode == "cancel":
        top = rc(["先ほどお送りした下記の依頼ですが、先方の都合によりキャンセルとさせてください。申し訳ありません。",
                  "下記の依頼は取り消しでお願いします。", "すみません、下記の件は不要になりました。取り下げます。",
                  "社内で対応が済んだため、下記の依頼は取消でお願いします。",
                  "状況が変わりましたので、下記は一旦保留でお願いします。", "先方との調整がつかなかったため、下記を取り下げます。"])
        prefix = rc(["Re: ", "RE: ", "【取消】", "Re: "])
        what = "取消"
    elif mode == "date":
        newd = fmt_date(ts.date() + dt.timedelta(days=ri(2, 12)), co.date_style)
        top = f"下記の依頼について、希望日を{newd}に変更してください。お手数をおかけします。"
        prefix = rc(["Re: ", "【変更】", "RE: "])
        what = "日程変更"
    elif mode == "value":
        if m["kind"] == "bulb":
            n2 = m["n"]
            while n2 == m["n"]:
                n2 = max(1, m["n"] + rc([1, 2, -1, -2]))
            top = f"下記の依頼の本数に誤りがありました。{m['n']}本ではなく、{n2}本でお願いします。"
        else:
            t2 = m["t_to"] + rc([-1, 1, 2])
            top = f"先ほどの依頼の変更後の設定温度を訂正します。{m['t_to']}℃ではなく、{t2}℃でお願いします。"
        prefix = rc(["【訂正】", "Re: ", "【訂正】"])
        what = "訂正"
    else:
        top = "同じ内容を2通送ってしまったかもしれません。重複分は無視してください。"
        prefix = rc(["Re: ", "再送："])
        what = "重複送信"
    body = frame(co, p, top, wrap_ok=False) + "\n\n" + quote_block(R0, co.quote_style)
    rec = mk(ts, prefix + R0["subject"], p.email, body, L_INQ, subtype="返信", meta=dict(co=co, p=p), ref=R0["uid"])
    return chal(rec, "C02", f"{what}メール。元メール=row{{ref}}({R0['label']})を引用。引用部は定型だが依頼ではない")


C03_SUBJ = ["蛍光灯の交換について", "管球交換のお願い", "照明が切れています", "電球交換のお願い", "{room}の電球", "照明の交換をお願いします",
            "蛍光灯が切れてます", "{floor}の照明", "球切れの件", "照明交換のお願い", "電球が切れました", "{fac_s} 管球の件"]
C03_BODY = [
    "{place}の蛍光灯が切れているので、交換をお願いします。{n}本ほどです。",
    "{room}の照明が1本切れかかっていて、ちらつきます。管球の交換をお願いできますか。ご都合のよい日で構いません。",
    "{cage}の上の電球が切れてしまいました。LEDの{kind}だと思います。交換お願いします。",
    "{floor}のトイレ前の廊下の電球が切れています。交換の手配をお願いします。",
    "共用部の{place}の灯りが消えたままです。球切れだと思うので交換をお願いしたいです。",
    "{date}にお伺いする予定なのですが、それまでに{place}の蛍光灯{n}本を交換しておいていただけますか。",
    "{room}の{rack}付近の{kind}が{n}本切れました。ラックの作業がしにくいので、できるだけ早く交換してください。",
    "いつも依頼フォームで送っているのですが、今回はメールで失礼します。{place}の管球が切れたので交換お願いします。型は前回と同じです。",
    "{room}入口の電球が切れています。脚立が必要な高さです。交換をお願いします。",
    "{place}の蛍光灯、2本とも点きません。交換お願いします。",
]
C04_SUBJ = ["空調の温度について", "空調温度変更のお願い", "設定温度を変えてください", "{room}の温度設定", "冷房の設定について", "空調設定のお願い",
            "{room}の空調", "温度設定の変更", "エアコンの設定温度", "空調の設定変更について"]
C04_BODY = [
    "{room}の空調の設定温度を{t_from}℃から{t_to}℃に変更していただけますか。ラックを追加したので、少し温度が上がりそうです。",
    "冷房の設定を{t_to}度にしてほしいです。{date}以降でお願いします。",
    "{room}の空調温度の件ですが、{t_to}℃に変更をお願いします。(現状は{t_from}℃です)",
    "省エネのため、{room}の設定温度を{t_to}℃にしたいと考えています。実施日をご連絡ください。",
    "{date}から{room}の設定温度を{t_to}℃にしてください。理由は新規サーバの稼働開始です。",
    "{room}のエアコンの温度を{t_to}度にしてもらえますか。期間は1週間で、その後は元に戻してください。",
    "いつもフォームで依頼していますが、今回は急ぎのためメールで失礼します。{room}の設定温度を{t_to}℃に変更してください。",
    "{room}の空調、今{t_from}度になっていますが、{t_to}度でお願いします。",
]
C03_LOC = ["{place}", "{room}の入口付近", "{floor}の{room}", "{rack}の上", "{cage}の中", "{floor}の共用廊下", "{room}の奥の列",
           "{room}の通路側", "{floor}のトイレ前の廊下", "搬入口"]
C03_STATE = ["蛍光灯が切れています", "照明が1本点きません", "電球が切れたようです", "管球が寿命のようで、ちらつきが出ています",
             "{kind}が{n}本切れました", "灯りが消えています", "{kind}が点灯しなくなりました",
             "照明が暗くなってきて、そろそろ寿命だと思います", "蛍光灯が{n}本、点きません"]
C03_REQ = ["交換をお願いします。", "交換していただけますか。", "交換の手配をお願いできますでしょうか。", "取り替えてください。",
           "新しいものに替えてもらえると助かります。", "交換お願いできますか？"]
C03_CTX = ["", "", "", "作業の邪魔になるので、", "{date}に入館予定なので、それまでに", "ご都合のよい日で構いません。", "脚立が必要だと思います。",
           "急ぎではありません。", "型は前回と同じです。"]


def compose_c03(ctx):
    """自然文の管球交換依頼を部品の組み合わせで作る。"""
    if rp(0.35):
        return rc(C03_SUBJ).format(**ctx), rc(C03_BODY).format(**ctx)
    loc, state, req = rc(C03_LOC), rc(C03_STATE), rc(C03_REQ)
    c = rc(C03_CTX)
    if c.endswith("。"):
        core = f"{loc}の{state}。{req}{c}"
    else:
        core = f"{loc}の{state}。{c}{req}"
    return rc(C03_SUBJ).format(**ctx), core.format(**ctx)


C04_LOC = ["{room}", "{floor}の{room}", "{cage}周辺", "{room}({floor})"]
C04_WHY = ["ラックを追加したためです", "新規サーバが稼働し始めるためです", "省エネ対応です", "冬場で冷えすぎるためです", "高負荷試験を行うためです",
           "ホットスポットが気になるためです", "", ""]
C04_WHEN = ["{date}以降でお願いします", "{date}から1週間だけ、その後は元に戻してください", "実施日はそちらで決めていただいて構いません",
            "今日中にお願いできれば助かります", "", ""]


def compose_c04(ctx):
    """自然文の空調温度変更依頼を部品の組み合わせで作る。"""
    if rp(0.35):
        return rc(C04_SUBJ).format(**ctx), rc(C04_BODY).format(**ctx)
    tf, tt = ctx["t_from"], ctx["t_to"]
    word = "下げて" if tt < tf else "上げて"
    acts = [f"の空調の設定温度を{tf}℃から{tt}℃に変更してください", f"の設定温度を{tt}℃にしてほしいです",
            f"の冷房を{tt}度に設定し直していただけますか", f"の空調温度を{tt}℃へ変更お願いします",
            f"のエアコンの温度を{tt}度にしてもらえますか", f"の温度設定を{tt}℃まで{word}ください",
            f"の空調ですが、今{tf}度なので{tt}度に{word}ください"]
    why, when = rc(C04_WHY), rc(C04_WHEN)
    core = rc(C04_LOC) + rc(acts) + "。" + (why + "。" if why else "") + (when + "。" if when else "")
    return rc(C04_SUBJ).format(**ctx), core.format(**ctx)


C05 = [
    ("サーバ室の設定温度について", "{room}の現在の設定温度は何度になっていますか。社内の運用基準と照らして確認したいです。"),
    ("空調温度変更の手続き", "空調の設定温度を変更したい場合、どのような手続きが必要ですか。依頼書の様式があれば教えてください。"),
    ("空調温度変更依頼書の再送", "空調温度変更の依頼用のフォーマットが見当たらなくなりました。最新版をメールで送っていただけますか。"),
    ("ラック温度アラートについて", "ラック前面の温度が{t2}℃を超えたとのアラートが出ました。設定温度の問題ではなく、空調が故障していないか確認してください。至急です。"),
    ("{room}が寒すぎます", "{room}で作業していると寒くて長時間作業できません。冷えすぎではないでしょうか。設定を確認したいです。"),
    ("停電作業中の空調", "来週の停電作業中は空調が止まりますか。{room}の温度が上がりすぎないか心配です。対策があれば教えてください。"),
    ("冬季の設定温度", "冬になっても{room}の設定温度は夏と同じなのでしょうか。省エネの観点から、見直しの予定があるか知りたいです。"),
    ("空調に関するクレーム", "先日、設定温度を変更していただいたのに、{room}の温度が全く変わっていません。どうなっていますか。"),
    ("夜間の空調", "夜間は空調の設定温度が自動で変わるのでしょうか。朝になると{room}が少し暑く感じます。"),
    ("空調機の吹き出し", "ラックの前面に当たる冷気が弱い気がします。設定温度というより、風向きやパネルの問題かもしれません。見ていただけますか。"),
    ("設定温度の確認", "{room}の設定温度が、先週は{t_from}℃だったと思うのですが、{t_to}℃に変わっていませんか。誰かが変更したのでしょうか。"),
    ("空調温度の履歴", "過去3か月の{room}の設定温度の変更履歴を知りたいです。提供いただけますか。"),
    ("設定温度が低すぎる気がします", "{room}がいつもより冷えている気がします。設定温度が変更されていないか確認できますか。変更依頼は出していません。"),
    ("温度ログの提供", "{room}のラック前面温度のログ(過去1週間分)をいただけますか。設定温度の変更と相関を見たいです。"),
    ("空調の運転状況", "{ac}は現在運転中でしょうか。表示パネルが消えているように見えます。"),
    ("空調の冷却能力について", "夏場に備えて、{room}の冷却能力の上限と、設定温度を下げた場合の限界を教えてください。"),
    ("温度に関する契約条件", "契約書に記載されている室温の保証範囲を確認したいです。{t_from}℃前後という認識で合っていますか。"),
    ("エアコンのリモコン", "{room}の壁にあるエアコンのリモコンは、私たちが操作してもよいのでしょうか。"),
    ("温度センサーの位置", "ラックの吸気温度を測るセンサーの位置を知りたいです。設定温度と実測値が合いません。"),
    ("空調停止の予定", "来月の空調機の点検で{room}の空調が止まる時間があるか教えてください。設定温度は維持されますか。"),
    ("設定温度を教えてほしいです", "{room}の設定温度を、至急教えてください。監査で必要です。"),
    ("温度の確認依頼", "{room}の温度が{t2}℃を超えていないか、確認してください。設定は変えなくて大丈夫です。"),
]
C06 = [
    ("管球交換の依頼先", "管球が切れたときの交換依頼は、このアドレスに送ればよいでしょうか。それとも別の窓口がありますか。"),
    ("管球交換の費用", "管球交換は有償ですか。以前お願いした分の請求内容を確認したいので、単価を教えてください。"),
    ("蛍光灯の自己交換", "蛍光灯の交換は、当社で行ってもよいでしょうか。脚立を借りられるのであれば、自分たちでやります。"),
    ("交換後すぐ切れました", "先日交換していただいた{room}の照明が、また切れました。同じ場所で3回目です。管球ではなく器具に問題があるのではないでしょうか。調べてください。"),
    ("LED化の予定", "{room}の蛍光灯は、今後LEDに順次交換される予定はありますか。交換周期や在庫の管理方法も知りたいです。"),
    ("管球交換依頼書の様式", "管球交換の依頼書の様式が変わったと聞きました。最新のものを送ってください。"),
    ("停電作業と照明", "停電作業のときに{floor}の照明が消える時間帯を教えてください。非常灯は点きますか。"),
    ("ラック内照明", "ラック内に設置している当社のLED照明が切れました。交換用の電球を預けたいのですが、お願いできますか。"),
    ("照明のスイッチ", "{room}の照明は人感センサーで点灯しますか。常時点灯にしたいのですが、方法を教えてください。"),
    ("照明が眩しい", "{room}の照明が眩しくて、モニターが見づらいです。照明を減らすことはできますか。"),
    ("交換完了の確認", "先週依頼した管球の交換は完了していますか。ラックの前を通ると、まだ暗いように見えます。"),
    ("照明の保証", "管球を交換した後の保証期間はありますか。すぐ切れた場合の扱いを知りたいです。"),
    ("交換用管球の持ち込み", "当社で購入した直管LEDを持ち込んで、交換してもらうことは可能ですか。"),
    ("照明の点灯時間", "{room}の照明は何時から何時まで点いていますか。夜間は消灯されますか。"),
    ("管球の型番", "{room}で使用している管球の型番を教えてください。予備を用意しておきたいです。"),
    ("照明の明るさ", "{floor}の廊下が暗いという声があります。管球の交換ではなく、照度を上げることはできますか。"),
    ("交換日の確認", "{date_past}にお願いした管球交換は、実施日がいつだったか教えてください。社内報告で必要です。"),
    ("非常照明の点検", "非常照明の点検結果を教えてください。交換が必要な管球があれば一覧でほしいです。"),
    ("照明スイッチの場所", "{room}の照明スイッチの場所を教えてください。夜間に入ったとき暗くて困りました。"),
    ("管球の在庫", "管球の在庫が何本あるか教えてほしいです。当社で用意する数の目安にします。"),
    ("管球交換の履歴", "{room}の管球交換の履歴を一覧でいただけますか。交換周期を把握したいです。"),
]


def gen_c05_06(code):
    pairs = C05 if code == "C05" else C06
    s, b = rc(pairs)
    rec = gen_custom([s], [b], L_INQ, "語彙混在", prefer_free=False)
    return chal(rec, code, "依頼ではなく質問・苦情・故障。他カテゴリの語彙を含むが問い合わせ")


def gen_c07():
    ts = rand_ts("biz")
    co, p = pick_sender(ts)
    ctx = make_ctx(co, p, ts)
    d, v = co.dialect_for(ts)
    who = f"{co.name} {p.full}"
    k = rc(["ic_add", "ic_del", "entry", "carry", "emergency"])
    if k == "ic_add":
        tag, title = "ICカード権限追加申請", "ICカード権限追加"
        pairs = [("申請種別", "新規発行・権限追加"), ("対象者", ctx["name2"]), ("所属", ctx["dept"]),
                 ("対象エリア", ctx["room"]), ("有効期間", f"{ctx['date']}から1年間"), ("申請者", who)]
    elif k == "ic_del":
        tag, title = "ICカード権限削除申請", "ICカード権限削除"
        pairs = [("対象者", ctx["name2"]), ("カード番号", ctx["card"]), ("削除希望日", ctx["date"]),
                 ("理由", rc(["退職", "異動", "契約終了"])), ("申請者", who)]
    elif k == "entry":
        tag, title = "入館申請", "入館申請"
        pairs = [("入館日時", f"{ctx['date']} {ctx['time']}頃"), ("入館者", f"{ctx['name2']} 他{ctx['n3'] - 1}名"),
                 ("所属", ctx["corp2"]), ("作業内容", rc(["機器入替", "ケーブル配線", "定期点検", "ラック設置"])),
                 ("作業場所", ctx["place"]), ("申請者", who)]
    elif k == "carry":
        tag, title = "搬入申請", "搬入"
        pairs = [("搬入日時", f"{ctx['date']} {ctx['time']}頃"), ("搬入物", ctx["eq"]), ("搬入口", "搬入口A"),
                 ("台車", rc(["要", "不要"])), ("EV予約", rc(["要", "不要"])), ("申請者", who)]
    else:
        tag, title = "緊急入館申請", "緊急入館"
        pairs = [("入館予定", f"本日 {ctx['time_n']}頃"), ("入館者", ctx["name2"]), ("同行者", rc(["なし", "1名", "2名"])),
                 ("目的", rc(["サーバ障害対応", "ストレージ障害対応", "ネットワーク機器の交換"])), ("申請者", who)]
    subj, body = render_form(co, p, ts, d, tag, title, pairs, ctx["fac_s"], ctx["place_s"])
    rec = mk(ts, subj, p.email, body, L_INQ, subtype=f"{title}(フォーム風)D{d}", meta=dict(co=co, p=p, ctx=ctx))
    return chal(rec, "C07", f"{title}。管球交換/空調の定型と同じ書式(D{d})だが別要件")


GENERIC_SUBJ = ["お願い", "ご連絡", "お世話になっております", "至急", "依頼", "作業について", "確認依頼", "先日の件",
                "Re: Re: Fw: 先日の件", "(件名なし)", ""]


def gen_c08(label):
    if label == L_BULB:
        rec = build_bulb(subject=rc(GENERIC_SUBJ))
        return chal(rec, "C08", "本文は定型の管球交換依頼。件名が汎用/空で手掛かりにならない", label=L_BULB)
    if label == L_AC:
        rec = build_ac(subject=rc(GENERIC_SUBJ))
        return chal(rec, "C08", "本文は定型の空調温度変更依頼。件名が汎用/空で手掛かりにならない", label=L_AC)
    sc_ = rc([SC_BY_KEY[k] for k in ("door_lock", "ic_add", "water_leak", "ac_fault", "power_ups", "building_damage",
                                     "delivery_move", "rules")])
    rec = gen_free(sc_)
    ctx = rec["meta"]["ctx"]
    if rp(0.65):
        rec["subject"] = rc([f"管球交換のお願い（{ctx['fac_s']}）", f"【管球交換依頼】{ctx['fac_s']} {ctx['place_s']}",
                             f"【空調温度変更依頼】{ctx['fac_s']} {ctx['room']}", f"空調温度変更のお願い（{ctx['fac_s']}）",
                             f"Re: 【管球交換依頼】{ctx['fac_s']} {ctx['place_s']}"])
        return chal(rec, "C08", "件名は定型依頼風だが本文は別件(前回スレッドの件名を流用)")
    rec["subject"] = rc(GENERIC_SUBJ)
    return chal(rec, "C08", "件名が汎用/空で、本文は別要件")


SHORT = [("お願い", "お願いします。"), ("至急", "至急対応をお願いします。"), ("先ほどの件", "先ほどの件、承知しました。"),
         ("(件名なし)", "よろしくお願いします。"), ("確認", "確認お願いします。"), ("Re:", "上記の件、お願いします。"),
         ("ご連絡", "添付のとおりです。ご確認ください。"), ("お世話になっております", "先日お話しした件です。詳細は後ほど送ります。"),
         ("至急対応願います", "現場にいます。電話に出られないのでメールで。"), ("無題", "写真を送ります。確認してください。"),
         ("【依頼】", "詳細は添付ファイルを確認してください。"), ("つながりません", "電話がつながらなかったので、メールします。折り返しをお願いします。"),
         ("了解です", "承知しました。"), ("ありがとうございます", "ありがとうございます。"), ("対応お願いします", "対応お願いします。"),
         ("至急", "急ぎです。"), ("先ほどの電話の件", "先ほどお電話した件です。メールでも残します。"), ("お疲れ様です", "よろしくお願いします。"),
         ("確認依頼", "添付をご確認ください。"), ("【至急】", "現場に来てください。")]


def gen_c09():
    ts = rand_ts("any")
    co, p = pick_sender(ts, vendor=None)
    s, b = rc(SHORT)
    body = b
    if p.sig and rp(0.5):
        body += "\n\n" + p.sig
    rec = mk(ts, s, p.email, body, L_INQ, subtype="情報不足", tmpl=f"短文:{s}", meta=dict(co=co, p=p))
    return chal(rec, "C09", "情報不足で人間が確認するしかない(自動確信は禁物)")


FWD_NOTICES = [
    ("【お知らせ】電気設備点検に伴う作業のご案内", "管理会社 設備担当 <fm-notice@bldg-mgmt.example>",
     "平素よりご利用いただきありがとうございます。下記のとおり電気設備の法定点検を実施いたします。\n\n日時：{date} 9:00〜17:00\n対象：{fac}全館\n影響：点検中、一部のエリアで空調および照明が一時的に停止する場合があります。\n\nご不便をおかけしますが、ご協力をお願いいたします。"),
    ("【重要】入館ルール改定のお知らせ", "セキュリティ管理室 <security@bldg-mgmt.example>",
     "入館ルールを下記のとおり改定します。\n・事前申請のない入館は原則お断りします。\n・同行者の氏名は入館前に登録してください。\n・ICカードの貸与は禁止です。\n\n詳細は別紙をご確認ください。"),
    ("消防設備点検の実施について", "管理会社 防災担当 <bosai@bldg-mgmt.example>",
     "消防法に基づく設備点検を実施します。点検時、感知器の作動試験により警報音が鳴りますが、訓練ですのでご安心ください。\n\n日時：{date} 10:00〜15:00"),
    ("【ご案内】定期清掃のスケジュール", "清掃委託先 <info@clean-service.example>",
     "共用部の定期清掃を下記のとおり行います。\n\n{date} 7:00〜9:00　廊下・エントランス\n作業中は通行をご遠慮いただく場合があります。"),
]
FWD_TOP = ["ご参考までに共有します。", "このお知らせの対象に当社のケージも含まれますか。確認をお願いします。",
           "社内から問い合わせが来ているのですが、どのように回答すればよいか教えてください。",
           "下記について、当社として何か対応が必要でしょうか。"]


def gen_c10(pool):
    if rp(0.4):
        R0 = rc(pool)
        m = R0["meta"]
        co = m["co"]
        ts = R0["ts"] + dt.timedelta(minutes=ri(30, 60 * 48))
        others = [q for q in co.people if q is not m["p"]] or co.people
        p = rc(others)
        top = rc(["社内から上がってきた依頼を転送します。この書式で問題ないか、確認をお願いします。",
                  "下記のメールは当社内でのやりとりです。重複して依頼していないか、確認させてください。"])
        body = frame(co, p, top, wrap_ok=False) + "\n\n---------- Forwarded message ----------\n" + quote_block(R0, co.quote_style)
        rec = mk(ts, "Fw: " + R0["subject"], p.email, body, L_INQ, subtype="転送", meta=dict(co=co, p=p), ref=R0["uid"])
        return chal(rec, "C10", "同僚の定型依頼を転送して確認を求める。依頼自体ではなく書式/重複の確認(元メール=row{ref})")
    ts = rand_ts("biz")
    co, p = pick_sender(ts)
    ctx = make_ctx(co, p, ts)
    s, frm, b = rc(FWD_NOTICES)
    top = rc(FWD_TOP)
    sent = ts - dt.timedelta(hours=ri(1, 30))
    quoted = (f"---------- Forwarded message ----------\nFrom: {frm}\nDate: {sent.year}/{sent.month}/{sent.day} {sent:%H:%M}\n"
              f"Subject: {s}\n\n" + b.format(**ctx))
    body = frame(co, p, top, wrap_ok=False) + "\n\n" + quoted
    rec = mk(ts, rc(["Fw: ", "FW: "]) + s, p.email, body, L_INQ, subtype="転送", meta=dict(co=co, p=p, ctx=ctx))
    return chal(rec, "C10", "外部の案内を転送しての確認・相談。本文に空調/照明の語を含む")


def _noise_defs(co, p, ctx, ts):
    vend = rc(VENDOR_DEFS)
    return [
        ("【自動返信】不在のお知らせ", p.email,
         f"お世話になっております。\n{p.full}は{ctx['date']}まで出張のため不在にしております。\n緊急のご用件は{ctx['name2']}までご連絡ください。\n\n{co.name}"),
        ("配信不能: " + rc(["管球交換のお願い", "【空調温度変更依頼】東京1DC", "ご連絡"]), "MAILER-DAEMON@mail-gw.example",
         "このメッセージは配信できませんでした。\n\n宛先: " + f"{rc(SURNAMES)[1]}@{co.domain}.example\n理由: 受信者のメールボックスが見つかりません。\n\nこの通知に返信しないでください。"),
        ("【ご案内】データセンター向け省エネ空調・LED照明のご提案", f"sales@{vend[2]}.example",
         f"{vend[0]}の営業担当です。弊社では、データセンター向けの高効率空調機や、管球交換が不要な長寿命LED照明の更新工事をご提案しております。設定温度の最適化によるランニングコスト削減事例もございます。ご興味がございましたら、お気軽にご連絡ください。"),
        ("【セミナー】停電対策とBCPの最新動向(参加無料)", f"event@{vend[2]}.example",
         "運用管理ご担当者様\n\n下記のとおりセミナーを開催いたします。停電時の空調・照明の維持と、入退館管理の考え方について解説します。\n\n日時：来月上旬 14:00〜16:00\n形式：オンライン\n\nお申し込みは専用ページからお願いします。"),
        ("【重要】メールボックスの容量超過について", "admin@mail-support-center.example",
         "お客様のメールボックスの容量が上限に達しました。24時間以内に下記のリンクから認証を行わない場合、アカウントが停止されます。\n\nhttps://mailbox-verify.example/auth?id=" + str(ri(100000, 999999)) + "\n\nメールサポートセンター"),
        ("【再送】未払い分のご請求について", "billing@accounts-notice.example",
         "未払いの請求書(PDF)を添付しております。至急ご確認のうえ、本日中にお支払いください。"),
        ("【周知】来週の定例会の会場変更", p.email,
         "各位\n\n来週の定例会ですが、会場が変更になります。新しい会場は本社7階の会議室Bです。開始時刻は変わりません。\n\n" + f"{co.name} {p.dept}"),
        ("招待状: 週次運用定例 @ 毎週火曜 10:00", p.email,
         f"{p.full}さんがあなたを予定に招待しました。\n\n件名：週次運用定例\n日時：毎週火曜日 10:00〜10:30\n場所：Web会議\n\n[承諾する] [辞退する]"),
        ("ビルメンテナンス通信 12月号", "newsletter@fm-news.example",
         "今月の特集：冬季の空調運転と省エネ対策。\n設定温度を1℃見直すだけで、消費電力は約数%変わります。そのほか、照明のLED化補助金の最新情報をお届けします。\n\n配信停止はこちらから。"),
        ("【アンケート】ご利用満足度調査のお願い", "survey@fm-survey.example",
         "平素よりご利用いただきありがとうございます。サービス向上のため、アンケートへのご協力をお願いします。所要時間は約3分です。"),
        ("【ご案内】ビル清掃サービスのご提案", f"sales@{vend[2]}.example",
         f"{vend[0]}です。データセンターの床下・ラック周辺の専門清掃をご提案しております。清掃後は空調効率が改善し、設定温度を下げずに運用できた事例もあります。無料見積を承ります。"),
        ("【重要】アカウントのセキュリティ確認のお願い", "security@account-check.example",
         "不審なログインを検知しました。以下より本人確認を行ってください。確認が完了しない場合、機能が制限されます。\n\nhttps://account-verify.example/check?id=" + str(ri(100000, 999999))),
        ("(自動送信)お問い合わせを受け付けました", "noreply@fm-ticket.example",
         f"お問い合わせを受け付けました。受付番号：{ri(10000, 99999)}\n担当者より順次ご連絡いたします。このメールは送信専用です。"),
        ("【不在通知】年末年始の休業について", p.email,
         f"お世話になっております。{co.name}は、年末年始の休業期間中、メールの確認ができません。緊急の場合は担当者の携帯までご連絡ください。"),
        ("【展示会のご案内】データセンター・ソリューション展", f"event@{vend[2]}.example",
         "省エネ空調、LED照明、入退室管理システムなど、最新のソリューションを一堂に展示します。事前登録で入場無料です。"),
    ]


def gen_c11():
    ts = rand_ts("any")
    co, p = pick_sender(ts)
    ctx = make_ctx(co, p, ts)
    s, sender, b = rc(_noise_defs(co, p, ctx, ts))
    rec = mk(ts, s, sender, b, L_INQ, subtype="ノイズ", tmpl=f"ノイズ:{s[:14]}", meta=dict(co=co, p=p))
    return chal(rec, "C11", "業務依頼ではない(自動返信/営業/配信エラー/不審メール等)。人間確認または対象外")


LONG_MAIN = ["ic_add", "door_lock", "building_damage", "power_ups", "progress", "billing", "expansion", "complaint", "water_leak"]
BG = [
    "先月、{room}の空調の設定温度を{t_from}℃から{t_to}℃に変更していただきました。おかげさまで、サーバの温度は安定しています。ありがとうございました。",
    "以前、管球交換をお願いした際には、脚立の手配から入館手続きまで、とても丁寧に対応していただきました。",
    "当社では来月から組織変更があり、運用体制が少し変わります。それに伴って、これまでのやり方を見直しているところです。",
    "先週の定期点検では、{room}の機器配置について一部指摘を受けました。ラックの位置を変えることも検討しています。",
    "年末に向けて、当社のシステム変更が集中する時期になります。入館や搬入が増えるため、事前に連絡しておきます。",
    "現在、サーバの入替プロジェクトが進んでおり、{room}を中心に作業が続いています。",
]


def gen_c12():
    ts = rand_ts("biz")
    co, p = pick_sender(ts)
    ctx = make_ctx(co, p, ts)
    main = SC_BY_KEY[rc(LONG_MAIN)]
    paras = [b.format(**ctx) for b in rng.sample(BG, 2)]
    paras.append(rc(["さて、本題ですが、", "それで本題なのですが、", ""]) + rc(main.bodies).format(**ctx))
    paras.append(rc(["長くなってしまいましたが、よろしくお願いします。", "背景が長くなりましたが、上記の件、ご確認をお願いします。"]))
    core = "\n\n".join(paras)
    body = frame(co, p, core)
    rec = mk(ts, rc(main.subjects).format(**ctx), p.email, body, L_INQ, subtype=main.jp, meta=dict(co=co, p=p))
    return chal(rec, "C12", f"背景に空調温度変更・管球交換の話が出るが、要件は『{main.jp}』")


def gen_c13(label):
    if label == L_BULB:
        rec = gen_custom(None, None, L_BULB, "自然文", noise=ri(2, 4), composer=compose_c03)
        note = "自然文の管球交換依頼に誤字・表記ゆれ多数"
    elif label == L_AC:
        rec = gen_custom(None, None, L_AC, "自然文", noise=ri(2, 4), composer=compose_c04)
        note = "自然文の空調温度変更依頼に誤字・表記ゆれ多数"
    else:
        rec = gen_free(rc(SC), noise=ri(2, 4))
        note = f"『{rec['subtype']}』に誤字・表記ゆれ多数"
    rec["body"] = variant_text(rec["body"])
    return chal(rec, "C13", note, label=label)


def gen_c14(kind):
    ts = rand_ts("biz")
    co, p = pick_sender(ts, need_form=True, vendor=False)
    ctx = make_ctx(co, p, ts)
    if kind == "bulb":
        k = ri(2, 4)
        rows = []
        for i in range(k):
            sp = rc(co.spaces)
            rows.append(f"{i + 1}. {fl_str(co, sp['floor'])} {sp['room']}　{rc(LAMP_KINDS)} {ri(1, 4)}本")
        core = f"管球交換をお願いします。対象は次の{k}か所です。\n" + "\n".join(rows) + f"\n希望日：{ctx['date']}"
        subj = rc([f"管球交換のお願い（{ctx['fac_s']}）", f"【管球交換依頼】{ctx['fac_s']} 複数箇所", f"管球交換依頼 {k}か所"])
        rec = mk(ts, subj, p.email, frame(co, p, core), L_BULB, subtype="同種複数", meta=dict(co=co, p=p))
        return chal(rec, "C14", f"同種({L_BULB})を{k}か所まとめて依頼。分類は管球交換、抽出は複数件", label=L_BULB)
    if kind == "ac":
        k = ri(2, 3)
        rows = []
        for i in range(k):
            r = rc(SERVER_ROOMS)
            a = ri(22, 26)
            rows.append(f"・{r}：{a}℃ → {a + rc([-2, -1, 1])}℃")
        core = "空調の設定温度の変更をお願いします。エリアと温度は次のとおりです。\n" + "\n".join(rows) + f"\n実施希望：{ctx['date']}"
        subj = rc([f"空調温度変更のお願い（{ctx['fac_s']}）", f"【空調温度変更依頼】{ctx['fac_s']} 複数エリア"])
        rec = mk(ts, subj, p.email, frame(co, p, core), L_AC, subtype="同種複数", meta=dict(co=co, p=p))
        return chal(rec, "C14", f"同種({L_AC})を{k}エリアまとめて依頼。分類は空調温度変更、抽出は複数件", label=L_AC)
    core = (f"以下の2件をお願いします。\n\n■管球交換\n場所：{ctx['place_s']}\n種類：{ctx['kind']} {ctx['n']}本\n\n"
            f"■空調温度変更\nエリア：{ctx['room']}\n設定温度：{ctx['t_from']}℃ → {ctx['t_to']}℃\n\n希望日：{ctx['date']}")
    subj = rc(["管球交換と空調温度変更のお願い", "作業依頼(2件)", "【依頼】管球交換・空調設定変更"])
    rec = mk(ts, subj, p.email, frame(co, p, core), L_INQ, subtype="異種混在", meta=dict(co=co, p=p))
    return chal(rec, "C14", "管球交換と空調温度変更が1通に同居。単一ラベルでは表せず人間確認", label=L_INQ,
                secondary=f"{L_BULB}|{L_AC}")


def gen_c15(kind):
    rec = build_bulb(urgent=True) if kind == "bulb" else build_ac(urgent=True)
    return chal(rec, "C15", "件名・本文に至急表記。分類は通常の定型と同じ", label=L_BULB if kind == "bulb" else L_AC)


REPLY_TOP = ["ご対応ありがとうございました。作業が完了していることを確認しました。", "完了のご連絡ありがとうございます。問題なく確認できました。",
             "対応状況はいかがでしょうか。まだ作業が行われた形跡がないようです。", "ご連絡が来ないのですが、手配は済んでいますか。",
             "ありがとうございました。今後も同様の依頼をする予定です。", "先ほどの件、承知しました。当日の立会いは当社で行います。",
             "いつも迅速に対応いただき助かっています。引き続きよろしくお願いします。", "完了報告を拝見しました。写真もありがとうございます。",
             "予定日の変更はありませんか。念のため確認です。", "作業の時間帯を教えてください。立会いの準備があります。"]


def gen_c16(pool):
    R0 = rc(pool)
    ts = R0["ts"] + dt.timedelta(minutes=ri(60, 60 * 72))
    m = R0["meta"]
    co = m["co"]
    p = m["p"] if rp(0.8) else wc(co.people, [q.weight for q in co.people])
    body = frame(co, p, rc(REPLY_TOP), wrap_ok=False) + "\n\n" + quote_block(R0, co.quote_style)
    rec = mk(ts, "Re: " + R0["subject"], p.email, body, L_INQ, subtype="返信", meta=dict(co=co, p=p), ref=R0["uid"])
    return chal(rec, "C16", f"お礼/完了確認/進捗確認。件名と引用部は{R0['label']}の定型だが新たな依頼ではない(元メール=row{{ref}})")


C17 = [
    ("{room}の湿度設定", "{room}の湿度設定を50%から45%に変更してもらえますか。静電気が気になります。", "湿度設定(温度ではない)"),
    ("空調の風量について", "{room}の空調の風量を弱にしてほしいです。ラック前の風が強すぎて作業しづらいです。", "風量変更(温度ではない)"),
    ("空調の運転スケジュール", "{room}の空調の運転スケジュールを、夜間も継続運転にしてください。", "運転スケジュール変更"),
    ("冬季の運転モード", "冬の間は{room}の空調を冷房から送風に切り替えたいです。", "運転モード変更"),
    ("非常灯のバッテリー", "{floor}の非常灯のバッテリー交換をお願いします。点検で指摘されました。", "非常灯バッテリー(管球ではない)"),
    ("誘導灯が点灯していません", "{floor}の誘導灯が点灯していません。消防設備なので、専門の業者の手配をお願いします。", "消防設備の誘導灯"),
    ("配電盤の表示灯", "{room}の配電盤の表示灯が切れています。交換が必要だと思います。", "電気設備の表示灯"),
    ("温度アラート閾値の変更", "ラック温度のアラート閾値を28℃から30℃に変更したいです。監視設定の変更は可能でしょうか。", "監視閾値(設定温度ではない)"),
    ("湿度の確認", "{room}の湿度が35%まで下がっています。加湿器の設定を上げてもらえますか。", "加湿設定(温度ではない)"),
    ("冷却水の温度", "冷却水の温度が上がっているようです。空調機側の設定を確認してください。", "冷却水温度(設定温度ではない)"),
    ("吹き出し口の向き", "ラック前の吹き出し口の向きを変えてほしいです。風が当たらない列があります。", "吹き出し口調整"),
    ("夜間の照明", "{room}の照明を夜間は消灯する設定に変更してほしいです。", "照明の点灯設定(管球ではない)"),
    ("誘導灯の交換", "{floor}の誘導灯のランプが切れています。交換をお願いします。", "誘導灯ランプ(消防設備)"),
    ("ラック内ファンの交換", "ラック内の冷却ファンが止まりました。交換用を預けるので取り替えてもらえますか。", "冷却ファン(顧客資産)"),
    ("温度設定の相談", "ラックの密度を上げる予定です。設定温度を変えるべきか相談したいです。", "設定温度の相談(変更依頼ではない)"),
    ("電球色への変更", "{room}の照明を白色から電球色に変えたいです。可能か教えてください。", "照明色の変更"),
]


def gen_c17():
    s, b, n = rc(C17)
    rec = gen_custom([s], [b], L_INQ, "近接別要件", prefer_free=False)
    return chal(rec, "C17", f"定型に近いが範囲外({n})。人間が判断")


C18 = [
    ("設定温度の変更について", "来月、{room}の設定温度を{t_to}℃に変更するかもしれません。変更する場合は、何日前までに連絡すればよいですか。"),
    ("温度について", "もし{room}の温度が下がらないようであれば、設定温度の変更をお願いするかもしれません。まずは様子を見ます。"),
    ("管球交換について", "管球交換は今回は見送ります。まだ点いているので、様子を見ることにしました。"),
    ("空調温度変更の件", "先日依頼した空調温度変更ですが、{t_from}℃のままで問題ないことがわかりました。変更は不要です。"),
    ("交換依頼の窓口", "蛍光灯が切れたら交換をお願いしたいのですが、依頼はこのメールアドレスでよいですか。今は問題ありません。"),
    ("照明の件", "管球交換をお願いするほどではないのですが、{room}の照明が少し暗い気がします。状況だけ確認していただけますか。"),
    ("設定温度の件", "空調の設定温度を下げてほしいという声が社内にありますが、私は現状のままでよいと考えています。変更の依頼は出しません。"),
    ("管球交換の取り下げ", "{date}に管球交換をお願いしていましたが、こちらで交換できたので不要です。"),
    ("温度設定の検討", "設定温度を{t_to}℃にしてもよいか、社内で検討中です。決まったら改めて依頼します。"),
    ("管球交換の受付", "照明が切れた場合の交換依頼は、1本からでも受け付けてもらえますか。今のところ切れてはいません。"),
    ("依頼の到達確認", "空調温度変更の依頼を出したつもりでしたが、送れていなかったかもしれません。届いていますか。"),
    ("温度変更の可否", "{room}の空調の温度を{t_to}℃にすることについて、可否だけ先に教えてください。可能であれば正式に依頼します。"),
    ("管球の予備", "管球が切れたときのために、予備を{n}本ほど預けておきたいです。預かってもらえますか。"),
    ("空調の設定変更", "来週の高負荷試験のとき、{room}の設定温度を一時的に変更したくなるかもしれません。その場合の当日対応は可能ですか。"),
]


def gen_c18():
    s, b = rc(C18)
    rec = gen_custom([s], [b], L_INQ, "否定・仮定・条件", prefer_free=False)
    return chal(rec, "C18", "管球交換/空調の語を含むが、否定・仮定・条件つきで現時点の依頼ではない")


# ----------------------------------------------------------------------------
# 全体生成
# ----------------------------------------------------------------------------
SEEN = set()
DUP_ACCEPTED = [0]


def uniq(fn, *a, **k):
    r = None
    for _ in range(40):
        r = fn(*a, **k)
        key = (r["subject"], r["body"], r["sender"])
        if key not in SEEN:
            SEEN.add(key)
            return r
    DUP_ACCEPTED[0] += 1
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--normal", type=int, default=6000)
    ap.add_argument("--challenging", type=int, default=800)
    ap.add_argument("--seed", type=int, default=20261215)
    ap.add_argument("--outdir", default="out")
    a = ap.parse_args()
    rng.seed(a.seed)
    for df in COMPANY_DEFS:
        COS.append(make_company(df))
    for df in VENDOR_DEFS:
        COS.append(make_company(df, vendor=True))

    n_bulb, n_ac = round(a.normal * 0.175), round(a.normal * 0.159)
    n_inq = a.normal - n_bulb - n_ac
    recs = [uniq(build_bulb) for _ in range(n_bulb)]
    recs += [uniq(build_ac) for _ in range(n_ac)]
    recs += [uniq(gen_free, wc(SC, SC_W)) for _ in range(n_inq)]
    cutoff = END - dt.timedelta(days=4)
    pool = [r for r in recs if r["label"] in (L_BULB, L_AC) and r["ts"].date() <= cutoff]

    sc_f = a.challenging / 430.0  # 17+1タイプの基準件数の合計(430件)に対する倍率

    _err = [0.0]  # 誤差拡散: 丸めの端数を次のタイプへ持ち越し、難問の合計が --challenging にほぼ一致するようにする

    def cnt(x):
        v = x * sc_f + _err[0]
        n = max(1, int(round(v)))
        _err[0] = v - n
        return n

    ch = []
    # 管球 70 / 空調 60 / 問い合わせ 270 (標準設定)
    for _ in range(cnt(45)):
        ch.append(chal(uniq(gen_custom, None, None, L_BULB, "自然文", composer=compose_c03), "C03",
                       "定型ではなく自然文の管球交換依頼(内容は管球交換)"))
    for _ in range(cnt(40)):
        ch.append(chal(uniq(gen_custom, None, None, L_AC, "自然文", composer=compose_c04), "C04",
                       "定型ではなく自然文の空調温度変更依頼(内容は空調温度変更)"))
    for lab, c in ((L_BULB, 6), (L_AC, 5), (L_INQ, 12)):
        ch += [uniq(gen_c08, lab) for _ in range(cnt(c))]
    for lab, c in ((L_BULB, 8), (L_AC, 8), (L_INQ, 8)):
        ch += [uniq(gen_c13, lab) for _ in range(cnt(c))]
    ch += [uniq(gen_c14, "bulb") for _ in range(cnt(6))]
    ch += [uniq(gen_c14, "ac") for _ in range(cnt(4))]
    ch += [uniq(gen_c14, "mixed") for _ in range(cnt(8))]
    ch += [uniq(gen_c15, "bulb") for _ in range(cnt(5))]
    ch += [uniq(gen_c15, "ac") for _ in range(cnt(3))]
    ch += [uniq(gen_c01, "bulb") for _ in range(cnt(12))]
    ch += [uniq(gen_c01, "ac") for _ in range(cnt(12))]
    ch += [uniq(gen_c02, pool) for _ in range(cnt(36))]
    ch += [uniq(gen_c05_06, "C05") for _ in range(cnt(32))]
    ch += [uniq(gen_c05_06, "C06") for _ in range(cnt(28))]
    ch += [uniq(gen_c07) for _ in range(cnt(32))]
    ch += [uniq(gen_c09) for _ in range(cnt(18))]
    ch += [uniq(gen_c10, pool) for _ in range(cnt(16))]
    ch += [uniq(gen_c11) for _ in range(cnt(22))]
    ch += [uniq(gen_c12) for _ in range(cnt(14))]
    ch += [uniq(gen_c16, pool) for _ in range(cnt(12))]
    ch += [uniq(gen_c17) for _ in range(cnt(8))]
    ch += [uniq(gen_c18) for _ in range(cnt(30))]
    recs += ch

    recs.sort(key=lambda r: (r["ts"], r["uid"]))
    seen_k = set()
    for r in recs:  # (送信日時, 送信者) を一意にする
        while (r["ts"], r["sender"]) in seen_k:
            r["ts"] += dt.timedelta(seconds=1)
        seen_k.add((r["ts"], r["sender"]))
    recs.sort(key=lambda r: (r["ts"], r["uid"]))
    rowno = {r["uid"]: i + 1 for i, r in enumerate(recs)}
    for r in recs:
        if r["ref"] is not None:
            r["note"] = r["note"].replace("{ref}", str(rowno[r["ref"]]))

    os.makedirs(a.outdir, exist_ok=True)
    with open(os.path.join(a.outdir, "mail_samples.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\r\n")
        w.writerow(["送信日時", "件名", "送信者メールアドレス", "本文"])
        for r in recs:
            w.writerow([r["ts"].strftime("%Y-%m-%d %H:%M:%S"), r["subject"], r["sender"], r["body"].replace("\r\n", "\n")])
    with open(os.path.join(a.outdir, "mail_answer_key.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\r\n")
        w.writerow(["row_no", "送信日時", "送信者メールアドレス", "正解ラベル", "副ラベル(混在時)", "難易度", "難問タイプ", "細分類",
                    "文面ID", "備考"])
        for i, r in enumerate(recs):
            w.writerow([i + 1, r["ts"].strftime("%Y-%m-%d %H:%M:%S"), r["sender"], r["label"], r["secondary"],
                        "難問" if r["difficulty"] == "challenging" else "通常", r["ctype"], r["subtype"], r["tmpl"], r["note"]])

    lab = Counter(r["label"] for r in recs)
    dif = Counter(r["difficulty"] for r in recs)
    print("total", len(recs), dict(lab), dict(dif), "dup_accepted", DUP_ACCEPTED[0])
    for k, v in sorted(Counter(r["ctype"] for r in recs if r["ctype"]).items()):
        print(" ", k, v)


if __name__ == "__main__":
    main()
