import os
import pandas as pd
from catboost import CatBoostClassifier, CatBoostRegressor
from sklearn.metrics import accuracy_score, mean_absolute_error
import warnings

warnings.filterwarnings('ignore')

def main():
    csv_file = "features_clubs_v3.csv"
    if not os.path.exists(csv_file):
        print(f"Error: Could not find {csv_file}. Please run feature_extractor.py first.")
        return

    print(f"Loading {csv_file}...")
    df = pd.read_csv(csv_file)
    
    df = df.sort_values(by="event_date").reset_index(drop=True)
    
    df['league_id'] = df['league_id'].astype(str)
    
    df = df.fillna(0)
    
    split_idx = int(len(df) * 0.8)
    train_df = df.iloc[:split_idx]
    test_df = df.iloc[split_idx:]
    
    print(f"Total Matches: {len(df)}")
    print(f"Training on: {len(train_df)} oldest matches")
    print(f"Testing on:  {len(test_df)} newest matches\n")
    
    targets = ['target_1x2', 'target_over25', 'target_btts', 'target_xg_home', 'target_xg_away']
    drop_cols = ['match_id', 'event_date'] + targets
    
    X_train = train_df.drop(columns=drop_cols)
    X_test = test_df.drop(columns=drop_cols)
    
    cat_features = ['league_id']
    
    def print_importance(model, name, top_n=5):
        importance = model.get_feature_importance()
        features = X_train.columns
        fi = sorted(zip(features, importance), key=lambda x: x[1], reverse=True)
        print(f"   [Feature Importance]")
        for i, (f, score) in enumerate(fi[:top_n]):
            print(f"   {i+1}. {f} ({score:.1f}%)")
            
    models_dir = os.path.join(os.path.dirname(__file__), 'models')
    os.makedirs(models_dir, exist_ok=True)
    
    print("Training Model 1: 1X2 Classifier...")
    model_1x2 = CatBoostClassifier(
        iterations=800, learning_rate=0.03, depth=6, 
        loss_function='MultiClass', eval_metric='Accuracy',
        early_stopping_rounds=50, verbose=False
    )
    model_1x2.fit(X_train, train_df['target_1x2'], eval_set=(X_test, test_df['target_1x2']), cat_features=cat_features)
    preds_1x2 = model_1x2.predict(X_test)
    acc_1x2 = accuracy_score(test_df['target_1x2'], preds_1x2)
    print(f"-> 1X2 Accuracy: {acc_1x2*100:.2f}%")
    print_importance(model_1x2, "1X2")
    model_1x2.save_model(os.path.join(models_dir, 'club_1x2.cbm'))
    print("-" * 50)

    print("Training Model 2: Over 2.5 Goals Classifier...")
    model_over = CatBoostClassifier(
        iterations=600, learning_rate=0.03, depth=5, 
        loss_function='Logloss', eval_metric='Accuracy',
        early_stopping_rounds=50, verbose=False
    )
    model_over.fit(X_train, train_df['target_over25'], eval_set=(X_test, test_df['target_over25']), cat_features=cat_features)
    preds_over = model_over.predict(X_test)
    acc_over = accuracy_score(test_df['target_over25'], preds_over)
    print(f"-> Over 2.5 Accuracy: {acc_over*100:.2f}%")
    model_over.save_model(os.path.join(models_dir, 'club_over25.cbm'))
    print("-" * 50)

    print("Training Model 3: BTTS Classifier...")
    model_btts = CatBoostClassifier(
        iterations=600, learning_rate=0.03, depth=5, 
        loss_function='Logloss', eval_metric='Accuracy',
        early_stopping_rounds=50, verbose=False
    )
    model_btts.fit(X_train, train_df['target_btts'], eval_set=(X_test, test_df['target_btts']), cat_features=cat_features)
    preds_btts = model_btts.predict(X_test)
    acc_btts = accuracy_score(test_df['target_btts'], preds_btts)
    print(f"-> BTTS Accuracy: {acc_btts*100:.2f}%")
    model_btts.save_model(os.path.join(models_dir, 'club_btts.cbm'))
    print("-" * 50)

    print("Training Model 4: Home xG Regressor...")
    model_xgh = CatBoostRegressor(
        iterations=600, learning_rate=0.03, depth=5, 
        loss_function='MAE', early_stopping_rounds=50, verbose=False
    )
    model_xgh.fit(X_train, train_df['target_xg_home'], eval_set=(X_test, test_df['target_xg_home']), cat_features=cat_features)
    preds_xgh = model_xgh.predict(X_test)
    mae_xgh = mean_absolute_error(test_df['target_xg_home'], preds_xgh)
    print(f"-> Home xG Error: Off by {mae_xgh:.3f} goals on average")
    print_importance(model_xgh, "Home xG")
    model_xgh.save_model(os.path.join(models_dir, 'club_xg_home.cbm'))
    print("-" * 50)

    print("Training Model 5: Away xG Regressor...")
    model_xga = CatBoostRegressor(
        iterations=600, learning_rate=0.03, depth=5, 
        loss_function='MAE', early_stopping_rounds=50, verbose=False
    )
    model_xga.fit(X_train, train_df['target_xg_away'], eval_set=(X_test, test_df['target_xg_away']), cat_features=cat_features)
    preds_xga = model_xga.predict(X_test)
    mae_xga = mean_absolute_error(test_df['target_xg_away'], preds_xga)
    print(f"-> Away xG Error: Off by {mae_xga:.3f} goals on average")
    model_xga.save_model(os.path.join(models_dir, 'club_xg_away.cbm'))
    print("-" * 50)

    print("Models trained and saved to bzzoiro_platform/ai/models/.")

if __name__ == '__main__':
    main()
