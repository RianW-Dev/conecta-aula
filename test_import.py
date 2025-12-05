#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script simples para testar se a aplicação pode ser importada corretamente
"""

import os
import sys

# Adicionar o diretório atual ao path
sys.path.insert(0, os.path.dirname(__file__))

try:
    print("Tentando importar Flask...")
    import flask

    print(f"✅ Flask importado com sucesso! Versão: {flask.__version__}")

    print("Tentando importar Werkzeug...")
    import werkzeug

    try:
        version = werkzeug.__version__
    except AttributeError:
        # Versões mais novas do Werkzeug podem não ter __version__
        version = "desconhecida"

    print(f"✅ Werkzeug importado com sucesso! Versão: {version}")

    print("Tentando importar Flask-Login...")
    import flask_login

    try:
        version = flask_login.__version__
    except AttributeError:
        version = "desconhecida"

    print(f"✅ Flask-Login importado com sucesso! Versão: {version}")

    print("Tentando importar Flask-WTF...")
    import flask_wtf

    try:
        version = flask_wtf.__version__
    except AttributeError:
        version = "desconhecida"

    print(f"✅ Flask-WTF importado com sucesso! Versão: {version}")

    print("Tentando importar a aplicação...")
    import app

    print("✅ Aplicação importada com sucesso!")

    print("Testando inicialização da app...")
    with app.app.app_context():
        print("✅ Contexto da aplicação funcionando!")

    print("\n🎉 Todos os testes passaram! A aplicação está pronta para uso.")

except ImportError as e:
    print(f"❌ Erro de importação: {e}")
    print("\n💡 Possíveis soluções:")
    print("1. Instale as dependências: pip install -r requirements.txt")
    print("2. Verifique se está usando o ambiente virtual correto")
    sys.exit(1)

except Exception as e:
    print(f"❌ Erro inesperado: {e}")
    print(f"Tipo do erro: {type(e).__name__}")
    sys.exit(1)
