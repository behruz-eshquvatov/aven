"""
export_resources.py  -  run ONCE, in Google Colab (a CPU runtime is enough)

Turns the old feature_resources.pkl (made during training) into feature_resources.json, which the Aven service can read
without scikit-learn. Upload these two files to Colab first:  feature_resources.pkl  and  ielts_features.py

    !pip install -q scikit-learn spacy pyspellchecker
    !python export_resources.py
"""
from ielts_features import FeatureExtractor

extractor = FeatureExtractor.load("feature_resources.pkl")
extractor.save("feature_resources.json")
print("TF-IDF terms:", len(extractor.vocab), "| common word pairs:", len(extractor.colloc_df))
print("Saved feature_resources.json - download it from the Files panel.")
