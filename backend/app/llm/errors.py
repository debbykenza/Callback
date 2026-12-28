class LLMError(Exception):
    """Le fournisseur d'IA n'a pas pu repondre. Le message est affiche tel quel dans le site
    (voir le gestionnaire dans app/main.py) : en francais, sans detail technique."""
