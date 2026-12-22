# Initial RUL Training Configurations

Historical variants only. The [saved evaluation notebook](../rul_prediction_random_forest.ipynb) records the reported 20-tree model and ONNX comparison.

### Creating a training- and testing-dataset
```python
X_train_set, X_test_set, y_train_set, y_test_set = train_test_split(X, y, test_size= 0.3, random_state=42)
```

### Creating a Random Forest regressor
```python
random_forest = RandomForestRegressor(n_estimators=80, n_jobs=-1 ,max_depth=None, random_state = 13)
```

### 'Training' the Random Forest using the training-dataset
```python
random_forest.fit(X_train_set, y_train_set)
```

# Changed RUL Training Configurations

### Creating a training- and testing-dataset
```python
X_train_set, X_test_set, y_train_set, y_test_set = train_test_split(X, y, test_size= 0.3, random_state=42)
```

### Creating a Random Forest regressor
```python
random_forest = RandomForestRegressor(n_estimators=20, n_jobs=2 ,max_depth=12, random_state = 13)
```

### 'Training' the Random Forest using the training-dataset
```python
random_forest.fit(X_train_set, y_train_set)
```