
import re
import math
from collections import Counter, defaultdict


STOP_WORDS = {
    "a", "an", "the", "is", "are", "was", "were", "am",
    "i", "we", "you", "he", "she", "they", "it", "my",
    "our", "your", "their", "this", "that", "these", "those",
    "to", "of", "in", "on", "at", "for", "from", "with",
    "and", "or", "but", "if", "as", "by", "be", "been",
    "have", "has", "had", "do", "does", "did", "can",
    "could", "would", "should", "will", "shall", "me",
    "please", "help", "need"
}


class SimpleTfidf:
    """A simple TF-IDF vectorizer implemented from scratch."""

    def __init__(self):
        self.documents = []
        self.vocabulary = {}
        self.idf = {}

    def tokenize(self, text):
        """Convert text into lowercase words and remove stop words."""
        text = text.lower()
        words = re.findall(r"[a-z0-9]+", text)
        return [word for word in words if word not in STOP_WORDS]

    def fit(self, documents):
        """Learn vocabulary and inverse document frequency."""
        self.documents = [self.tokenize(doc) for doc in documents]

        all_words = sorted({
            word
            for document in self.documents
            for word in document
        })

        self.vocabulary = {
            word: index for index, word in enumerate(all_words)
        }

        total_documents = len(self.documents)

        document_frequency = Counter()

        for document in self.documents:
            document_frequency.update(set(document))

        self.idf = {
            word: math.log(
                (1 + total_documents) / (1 + document_frequency[word])
            ) + 1
            for word in self.vocabulary
        }

        return self

    def transform_one(self, text):
        """Convert one text into a TF-IDF vector."""
        words = self.tokenize(text)
        word_counts = Counter(words)
        total_words = len(words)

        vector = {}

        if total_words == 0:
            return vector

        for word, count in word_counts.items():
            if word in self.vocabulary:
                tf = count / total_words
                vector[word] = tf * self.idf[word]

        return vector

    def fit_transform(self, documents):
        """Fit the vectorizer and transform the training documents."""
        self.fit(documents)
        return [self.transform_one(doc) for doc in documents]

    def transform(self, documents):
        """Transform new documents using the learned vocabulary."""
        return [self.transform_one(doc) for doc in documents]


def cosine_similarity(vector_a, vector_b):
    """Calculate cosine similarity between two sparse vectors."""

    if not vector_a or not vector_b:
        return 0.0

    dot_product = sum(
        value * vector_b.get(word, 0.0)
        for word, value in vector_a.items()
    )

    magnitude_a = math.sqrt(sum(
        value ** 2 for value in vector_a.values()
    ))

    magnitude_b = math.sqrt(sum(
        value ** 2 for value in vector_b.values()
    ))

    if magnitude_a == 0 or magnitude_b == 0:
        return 0.0

    return dot_product / (magnitude_a * magnitude_b)


class TicketClassifier:
    """Classify tickets by comparing them with labelled examples."""

    THRESHOLD = 0.15

    def __init__(self, training_tickets):
        self.vectorizer = SimpleTfidf()

        self.texts = [ticket["text"] for ticket in training_tickets]
        self.labels = [ticket["category"] for ticket in training_tickets]

        self.vectors = self.vectorizer.fit_transform(self.texts)

    def predict(self, text):
        """Return the predicted category and its similarity score."""

        new_vector = self.vectorizer.transform_one(text)

        category_scores = defaultdict(list)

        for vector, category in zip(self.vectors, self.labels):
            score = cosine_similarity(new_vector, vector)
            category_scores[category].append(score)

        if not category_scores:
            return "other", 0.0

        average_scores = {
            category: sum(scores) / len(scores)
            for category, scores in category_scores.items()
        }

        best_category = max(
            average_scores,
            key=average_scores.get
        )

        best_score = average_scores[best_category]

        if best_score < self.THRESHOLD:
            return "other", best_score

        return best_category, best_score
