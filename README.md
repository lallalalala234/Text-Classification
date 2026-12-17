# メール分類

データセンター運用窓口に届くメールを、内容に応じて分類するためのプロジェクトです。現在は、合成メールデータを作るスクリプトと、そのメールおよび正解ラベルのCSVを含みます。

## 現在のデータ

`gen_mail_samples.py` は、架空の会社・担当者・施設などを使ってメールを生成します。定型書式や自由文、文体の違いを組み合わせ、通常例に加えて、取消・訂正、件名と本文の不一致、誤字、複数依頼、否定表現などの難しい例も作ります。

- `mail_samples.csv`: 送信日時、件名、送信者メールアドレス、本文
- `mail_answer_key.csv`: メール行番号に対応する正解ラベル、難易度、難問タイプなど

現行スクリプトのメール文面は、Pythonで用意した語句・書式・場面を組み合わせて生成しています。すべて架空のデータです。

## 現行データ生成スクリプトの実行

```bash
python gen_mail_samples.py --normal 6000 --challenging 800 --seed 20261215 --outdir out
```

- `--normal`: 通常メールの件数
- `--challenging`: 難問メールの件数
- `--seed`: 乱数シード。同じ条件で再生成するときに指定します。
- `--outdir`: CSVの出力先

実行にはPython 3が必要です。現行スクリプトは標準ライブラリを使い、出力先フォルダに `mail_samples.csv` と `mail_answer_key.csv` を作成します。

## ナイーブベイズによる分類

`classify_mail_nb.py` は、件名と本文を文字 n-gram のTF-IDF特徴量に変換し、Multinomial Naive Bayesでメールを分類します。文字 n-gram を使うため、日本語の単語分割器は不要です。学習・評価時は正解キーの `row_no` を使ってメールとラベルを対応させ、層化した訓練・評価データに分けて分類レポートと混同行列を表示します。

scikit-learnとjoblibが必要です。

```bash
python -m pip install scikit-learn joblib
```

学習と評価を実行する例:

```bash
python classify_mail_nb.py --samples mail_samples.csv --answers mail_answer_key.csv
```

### 分類レポートの見方

学習・評価を実行すると、評価用メールに対する分類レポートと混同行列が表示されます。

- `precision`（適合率）: そのラベルだと予測したメールのうち、実際にそのラベルだった割合です。誤ってそのラベルに分類したメールが少ないほど高くなります。
- `recall`（再現率）: 実際にそのラベルだったメールのうち、正しく見つけられた割合です。見落としが少ないほど高くなります。
- `f1-score`: 適合率と再現率のバランスを表す値です。どちらか一方だけが高い場合は低くなります。
- `support`: 評価データに含まれる、そのラベルのメール数です。件数が少ないラベルの指標は変動しやすいため、数値とあわせて確認してください。
- `accuracy`: 全評価メールのうち、正しく分類できた割合です。
- `macro avg`: 各ラベルの指標を、メール数にかかわらず同じ重みで平均した値です。
- `weighted avg`: 各ラベルのメール数を重みにして平均した値です。件数の多いラベルの影響を強く受けます。

混同行列は、表示されたラベル順で**行が正解ラベル、列が予測ラベル**です。対角線上の数は正しく分類した件数で、対角線以外の数は誤分類した件数です。たとえば、管球交換の行にある空調温度変更の列の値は、実際は管球交換だったのに空調温度変更と予測したメール数を表します。

全体のaccuracyだけでなく、目的に応じて各ラベルのprecision・recallと混同行列を確認してください。特に、依頼の見落としを減らしたい場合はrecall、誤った担当への振り分けを減らしたい場合はprecisionが参考になります。

全データで再学習したモデルを保存する例:

```bash
python classify_mail_nb.py --samples mail_samples.csv --answers mail_answer_key.csv --model-out mail_nb_model.joblib
```

新しいメールを分類する場合は、入力CSVに `件名` と `本文` の列を用意します。保存済みモデルで予測し、予測ラベルと各ラベルのスコアをCSVに出力します。

```bash
python classify_mail_nb.py --predict new_mails.csv --model mail_nb_model.joblib --predictions-out predictions.csv
```

予測では、最上位と2番目のカテゴリのスコア差が既定値の `0.10` 未満の場合、予測ラベルを `要確認` とします。しきい値は `--review-margin` で変更できます。ナイーブベイズではスコア差は確率の差です。

```bash
python classify_mail_nb.py --predict new_mails.csv --model mail_nb_model.joblib --review-margin 0.15
```

## 線形SVMによる分類

`classify_mail_svm.py` は、ナイーブベイズ版と同じメールCSV・正解ラベルCSVを使い、件名と本文を文字 n-gram のTF-IDFに変換してLinearSVC（線形SVM）で分類します。学習・評価では分類レポートと混同行列を表示します。`--model-out` を指定すると全データで学習したモデルを保存でき、`--predict` では予測結果をCSVに出力できます。

```bash
python classify_mail_svm.py --samples mail_samples.csv --answers mail_answer_key.csv
```

```bash
python classify_mail_svm.py --samples mail_samples.csv --answers mail_answer_key.csv --model-out mail_svm_model.joblib
python classify_mail_svm.py --predict new_mails.csv --model mail_svm_model.joblib --predictions-out predictions.csv
```

予測では、最上位と2番目のカテゴリの判定スコア差が既定値の `0.2` 未満の場合、予測ラベルを `要確認` とします。しきい値は `--review-margin` で変更できます。予測CSVの判定スコアとスコア差はSVMの分類境界に基づく値であり、確率ではありません。値を確信度の確率として解釈しないでください。しきい値は評価データで要確認件数と誤分類のバランスを確認して調整してください。

```bash
python classify_mail_svm.py --predict new_mails.csv --model mail_svm_model.joblib --review-margin 0.3
```

## ロジスティック回帰による分類

`classify_mail_logreg.py` は、件名と本文を文字 n-gram のTF-IDFに変換し、scikit-learnのロジスティック回帰で分類します。ほかの分類スクリプトと同じCSV形式を使い、分類レポートと混同行列の表示、モデル保存、新しいメールの予測に対応します。予測時は上位2カテゴリの確率差が既定値 `0.10` 未満なら「要確認」にします。`--review-margin` で変更できます。

損失関数はこのスクリプトでは明示的に計算せず、学習時にscikit-learnの`LogisticRegression`がロジスティック損失（多クラスの場合は交差エントロピー損失）と正則化項を含む目的関数を最小化します。この実装では正則化を有効にしており、既定値のL2正則化と`C=1.0`を使用しています。`C`の値が小さいほど正則化が強くなり、`C=1.0`は正則化項の係数が概ね`1/C`です。クラス重みは`class_weight=None`のため調整しません。

```bash
python classify_mail_logreg.py --samples mail_samples.csv --answers mail_answer_key.csv --model-out mail_logreg_model.joblib
python classify_mail_logreg.py --predict new_mails.csv --model mail_logreg_model.joblib --predictions-out predictions.csv
```

