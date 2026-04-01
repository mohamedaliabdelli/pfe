import os
import yaml
from pathlib import Path

def load_config():
    """
    Charge la configuration de l'application depuis un fichier YAML.
    Fallback vers des valeurs par défaut si le fichier n'existe pas.
    """
    # Chemin relatif du fichier config
    config_dir = Path(__file__).parent.parent / 'config'
    config_file = config_dir / 'config.yaml'
    
    try:
        if config_file.exists():
            with open(config_file, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
                if config:
                    return config
    except Exception as e:
        print(f"⚠️  Erreur lors de la lecture de {config_file}: {e}")
    
    # Configuration par défaut
    return {
        'port': 5000,
        'debug': True,
        'database': 'sqlite:///incidents.db',
        'secret_key': 'dev-secret-key-change-in-production'
    }

def get_config():
    """Alias pour load_config()"""
    return load_config()