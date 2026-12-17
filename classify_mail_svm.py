#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TF-IDF (文字 n-gram) と線形SVMによるメール分類。

学習・評価:
  python classify_mail_svm.py --samples mail_samples.csv --answers mail_answer_key.csv

モデルを保存:
  python classify_mail_svm.py --samples mail_samples.csv --answers mail_answer_key.csv --model-out mail_svm_model.joblib

新しいメールを分類:
  python classify_mail_svm.py --predict new_mails.csv --model mail_svm_model.joblib --predictions-out predictions.csv
"""
import argparse
import csv

try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics import classification_report, confusion_matrix
    from sklearn.model_selection import train_test_split
    from sklearn.pipeline import Pipeline
    from sklearn.svm import LinearSVC
    import joblib
except ImportError as exc:
    raise SystemExit(
        "必要なライブラリがありません。次を実行してください: python -m pip install scikit-learn joblib"
    ) from exc


def read_csv(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def make_text(row):
    return f"件名 {(row.get('件名') or '').strip()}\n本文 {(row.get('本文') or '').strip()}"


def build_model():
    return Pipeline([
        ("tfidf", TfidfVectorizer(
            analyzer="char", ngram_range=(2, 5), min_df=2,
            sublinear_tf=True, max_features=300_000,
        )),
        ("classifier", LinearSVC(C=1.0, class_weight=None, random_state=42)),
    ])


def load_training_data(samples_path, answers_path):
    samples = read_csv(samples_path)
    answers = read_csv(answers_path)
    if not samples or not answers:
        raise ValueError("メールCSVまたは正解ラベルCSVにデータ行がありません。")
    if not {"件名", "本文"}.issubset(samples[0]):
        raise ValueError("メールCSVには「件名」「本文」列が必要です。")
    if not {"row_no", "正解ラベル"}.issubset(answers[0]):
        raise ValueError("正解ラベルCSVには「row_no」「正解ラベル」列が必要です。")
    labels_by_row = {int(row["row_no"]): row["正解ラベル"].strip() for row in answers}
    texts, labels = [], []
    for row_no, row in enumerate(samples, start=1):
        label = labels_by_row.get(row_no)
        if label:
            texts.append(make_text(row))
            labels.append(label)
    if len(texts) < 2 or len(set(labels)) < 2:
        raise ValueError("分類には、複数ラベルを含む2件以上の対応データが必要です。")
    return texts, labels


def train_and_evaluate(args):
    texts, labels = load_training_data(args.samples, args.answers)
    counts = {label: labels.count(label) for label in set(labels)}
    if min(counts.values()) < 2:
        raise ValueError("層化分割には各ラベル2件以上が必要です。")
    x_train, x_test, y_train, y_test = train_test_split(
        texts, labels, test_size=args.test_size, random_state=args.seed, stratify=labels
    )
    model = build_model().fit(x_train, y_train)
    predicted = model.predict(x_test)
    print(f"全件数: {len(texts)} / 学習: {len(x_train)} / 評価: {len(x_test)}")
    print("\n分類レポート:")
    print(classification_report(y_test, predicted, zero_division=0))
    label_order = sorted(set(labels))
    print("混同行列 (行=正解, 列=予測; ラベル順: " + ", ".join(label_order) + "):")
    print(confusion_matrix(y_test, predicted, labels=label_order))
    if args.model_out:
        joblib.dump(build_model().fit(texts, labels), args.model_out)
        print(f"全データで学習したモデルを保存しました: {args.model_out}")


def predict(args):
    model = joblib.load(args.model)
    rows = read_csv(args.predict)
    if rows and not {"件名", "本文"}.issubset(rows[0]):
        raise ValueError("予測用CSVには「件名」「本文」列が必要です。")
    texts = [make_text(row) for row in rows]
    labels = model.predict(texts) if texts else []
    # LinearSVCのdecision_functionは確率ではなく、分類境界からの符号付きスコア。
    margins = model.decision_function(texts) if texts else []
    classes = list(model.classes_)
    with open(args.predictions_out or "mail_predictions.csv", "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, lineterminator="\r\n")
        writer.writerow(["件名", "予測ラベル", "上位2カテゴリ差", "上位カテゴリスコア", "ラベル別判定スコア"])
        for row, label, scores in zip(rows, labels, margins):
            if len(classes) == 2:
                score_list = [-float(scores), float(scores)]
            else:
                score_list = [float(value) for value in scores]
            ranked = sorted(zip(classes, score_list), key=lambda item: item[1], reverse=True)
            details = " / ".join(f"{name}:{score:.4f}" for name, score in ranked)
            margin = ranked[0][1] - ranked[1][1] if len(ranked) > 1 else float("inf")
            final_label = ranked[0][0] if margin >= args.review_margin else "要確認"
            writer.writerow([row.get("件名", ""), final_label, f"{margin:.4f}", f"{ranked[0][1]:.4f}", details])
    print(f"{len(rows)}件の予測を保存しました: {args.predictions_out or 'mail_predictions.csv'}")


def main():
    parser = argparse.ArgumentParser(description="TF-IDF文字 n-gram + LinearSVCでメールを分類")
    parser.add_argument("--samples", default="mail_samples.csv", help="学習メールCSV")
    parser.add_argument("--answers", default="mail_answer_key.csv", help="正解ラベルCSV")
    parser.add_argument("--test-size", type=float, default=0.2, help="評価用データの割合 (既定: 0.2)")
    parser.add_argument("--seed", type=int, default=42, help="データ分割の乱数シード")
    parser.add_argument("--model-out", help="全データで学習したモデルの保存先")
    parser.add_argument("--predict", help="分類するメールCSV (件名・本文列が必要)")
    parser.add_argument("--model", help="予測に使う保存済みモデル")
    parser.add_argument("--predictions-out", help="予測CSVの保存先 (既定: mail_predictions.csv)")
    parser.add_argument("--review-margin", type=float, default=0.2,
                        help="上位2カテゴリのスコア差がこの値未満なら「要確認」(既定: 0.2)")
    args = parser.parse_args()
    if args.predict:
        if not args.model:
            parser.error("--predict を使う場合は --model も指定してください。")
        if args.review_margin < 0:
            parser.error("--review-margin は0以上を指定してください。")
        predict(args)
    else:
        if not 0 < args.test_size < 1:
            parser.error("--test-size は0より大きく1より小さい値を指定してください。")
        train_and_evaluate(args)


if __name__ == "__main__":
    main()
