# Tesla Stock Predictor App

A simple local app that predicts TSLA closing price using a Random Forest model.

## 1) Install dependencies

```bash
cd /home/user01/.openclaw/workspace
pip install -r requirements.txt
```

## 2) Run app

```bash
streamlit run tesla_predict_app.py
```

## 3) Use it

- Change prediction horizon (1-10 days)
- Change history window
- Change model size (trees)
- View backtest chart + MAE

## Notes

- This is for learning/demo only, not investment advice.
- Model uses historical price/volume features only.
