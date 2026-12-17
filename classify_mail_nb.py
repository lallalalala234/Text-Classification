#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TF-IDF (文字 n-gram) とナイーブベイズによるメール分類。

学習・評価:
  python classify_mail_nb.py --samples mail_samples.csv --answers mail_answer_key.csv

モデルを保存:
  python classify_mail_nb.py --samples mail_samples.csv --answers mail_answer_key.csv --model-out mail_nb_model.joblib

新しいメールを分類:
  python classify_mail_nb.py --predict new_mails.csv --model mail_nb_model.joblib --predictions-out predictions.csv
"""
import argparse
import csv

try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics import classification_report, confusion_matrix
    from sklearn.model_selection import train_test_split
    from sklearn.naive_bayes import MultinomialNB
    from sklearn.pipeline import Pipeline
    import joblib
except ImportError as exc:
    raise SystemExit(
        "必要なライブラリがありません。次を実行してください: python -m pip install scikit-learn joblib"
    ) from exc


def read_csv(path):
    # 生成CSVはUTF-8 BOM付き。utf-8-sigならBOMの有無をどちらも扱える。
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def make_text(row):
    """件名と本文を連結。文字 n-gram は日本語の分かち書きに依存しない。"""
    subject = (row.get("件名") or "").strip()
    body = (row.get("本文") or "").strip()
    return f"件名 {subject}\n本文 {body}"


def build_model():
    return Pipeline([
        ("tfidf", TfidfVectorizer(
            analyzer="char",
            ngram_range=(2, 5),
            min_df=2,
            sublinear_tf=True,
            max_features=300_000,
        )),
        ("classifier", MultinomialNB(alpha=0.1)),
    ])


def load_training_data(samples_path, answers_path):
    samples = read_csv(samples_path)
    answers = read_csv(answers_path)
    if not samples or not answers:
        raise ValueError("メールCSVまたは正解ラベルCSVにデータ行がありません。")
    needed_samples = {"件名", "本文"}
    needed_answers = {"row_no", "正解ラベル"}
    if not needed_samples.issubset(samples[0]):
        raise ValueError("メールCSVには「件名」「本文」列が必要です。")
    if not needed_answers.issubset(answers[0]):
        raise ValueError("正解ラベルCSVには「row_no」「正解ラベル」列が必要です。")

    # 回答キーの row_no は mail_samples.csv のデータ行番号 (1始まり)。
    labels_by_row = {int(r["row_no"]): r["正解ラベル"].strip() for r in answers}
    texts, labels = [], []
    for row_no, row in enumerate(samples, start=1):
        label = labels_by_row.get(row_no)
        if label and make_text(row).strip():
            texts.append(make_text(row))
            labels.append(label)
    if len(texts) < 2 or len(set(labels)) < 2:
        raise ValueError("分類には、複数ラベルを含む2件以上の対応データが必要です。")
    return texts, labels


def train_and_evaluate(args):
    texts, labels = load_training_data(args.samples, args.answers)
    counts = {}
    for label in labels:
        counts[label] = counts.get(label, 0) + 1
    if min(counts.values()) < 2:
        raise ValueError("層化分割には各ラベル2件以上が必要です。")

    x_train, x_test, y_train, y_test = train_test_split(
        texts, labels, test_size=args.test_size, random_state=args.seed, stratify=labels
    )
    model = build_model()
    model.fit(x_train, y_train)
    predicted = model.predict(x_test)
    print(f"全件数: {len(texts)} / 学習: {len(x_train)} / 評価: {len(x_test)}")
    print("\n分類レポート:")
    print(classification_report(y_test, predicted, zero_division=0))
    label_order = sorted(set(labels))
    print("混同行列 (行=正解, 列=予測; ラベル順: " + ", ".join(label_order) + "):")
    print(confusion_matrix(y_test, predicted, labels=label_order))

    if args.model_out:
        # 評価後、全データで再学習したモデルを保存する。
        final_model = build_model().fit(texts, labels)
        joblib.dump(final_model, args.model_out)
        print(f"全データで学習したモデルを保存しました: {args.model_out}")


def predict(args):
    model = joblib.load(args.model)
    rows = read_csv(args.predict)
    if rows and not {"件名", "本文"}.issubset(rows[0]):
        raise ValueError("予測用CSVには「件名」「本文」列が必要です。")
    texts = [make_text(row) for row in rows]
    probabilities = model.predict_proba(texts) if texts else []
    classes = list(model.classes_)
    out_path = args.predictions_out or "mail_predictions.csv"
    with open(out_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, lineterminator="\r\n")
        writer.writerow(["件名", "予測ラベル", "上位2カテゴリ差", "上位カテゴリ確率", "ラベル別確率"])
        for row, probs in zip(rows, probabilities):
            ranked = sorted(zip(classes, probs), key=lambda item: item[1], reverse=True)
            details = " / ".join(f"{name}:{prob:.4f}" for name, prob in ranked)
            margin = ranked[0][1] - ranked[1][1] if len(ranked) > 1 else 1.0
            label = ranked[0][0] if margin >= args.review_margin else "要確認"
            writer.writerow([row.get("件名", ""), label, f"{margin:.4f}", f"{ranked[0][1]:.4f}", details])
    print(f"{len(rows)}件の予測を保存しました: {out_path}")


def main():
    parser = argparse.ArgumentParser(description="TF-IDF文字 n-gram + Multinomial Naive Bayes でメールを分類")
    parser.add_argument("--samples", default="mail_samples.csv", help="学習メールCSV")
    parser.add_argument("--answers", default="mail_answer_key.csv", help="正解ラベルCSV")
    parser.add_argument("--test-size", type=float, default=0.2, help="評価用データの割合 (既定: 0.2)")
    parser.add_argument("--seed", type=int, default=42, help="データ分割の乱数シード")
    parser.add_argument("--model-out", help="全データで学習したモデルの保存先")
    parser.add_argument("--predict", help="分類するメールCSV (件名・本文列が必要)")
    parser.add_argument("--model", help="予測に使う保存済みモデル")
    parser.add_argument("--predictions-out", help="予測CSVの保存先 (既定: mail_predictions.csv)")
    parser.add_argument("--review-margin", type=float, default=0.10,
                        help="上位2カテゴリの確率差がこの値未満なら「要確認」(既定: 0.10)")
    args = parser.parse_args()

    if args.predict:
        if not args.model:
            parser.error("--predict を使う場合は --model も指定してください。")
        if not 0 <= args.review_margin <= 1:
            parser.error("--review-margin は0以上1以下で指定してください。")
        predict(args)
    else:
        if not 0 < args.test_size < 1:
            parser.error("--test-size は0より大きく1より小さい値を指定してください。")
        train_and_evaluate(args)


if __name__ == "__main__":
    main()
