#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script de inicialização para o Conecta Aula
Contorna problemas de política de execução do PowerShell no Windows
"""

import os
import platform
import subprocess
import sys


def main():
    print("🚀 Conecta Aula - Script de Inicialização")
    print("=" * 50)

    # Verificar se estamos no diretório correto
    if not os.path.exists("app.py"):
        print("❌ Erro: app.py não encontrado!")
        print("   Execute este script no diretório raiz do projeto.")
        sys.exit(1)

    # Verificar se o ambiente virtual existe
    venv_python = None
    if platform.system() == "Windows":
        venv_python = os.path.join("venv", "Scripts", "python.exe")
    else:
        venv_python = os.path.join("venv", "bin", "python")

    if os.path.exists(venv_python):
        print("✅ Ambiente virtual encontrado!")
        python_cmd = venv_python
    else:
        print("⚠️  Ambiente virtual não encontrado, usando Python do sistema.")
        python_cmd = "python"

    # Verificar se as dependências estão instaladas
    try:
        print("🔍 Verificando dependências...")
        result = subprocess.run(
            [python_cmd, "-c", "import flask, flask_wtf, flask_login"],
            capture_output=True,
            text=True,
        )
        if result.returncode == 0:
            print("✅ Dependências básicas encontradas!")
        else:
            print("❌ Dependências não encontradas!")
            print("💡 Instalando dependências...")
            subprocess.run(
                [python_cmd, "-m", "pip", "install", "-r", "requirements.txt"],
                check=True,
            )
            print("✅ Dependências instaladas!")
    except Exception as e:
        print(f"❌ Erro ao verificar dependências: {e}")
        print("💡 Tente instalar manualmente: pip install -r requirements.txt")

    # Testar se a aplicação pode ser importada
    try:
        print("🧪 Testando importação da aplicação...")
        result = subprocess.run(
            [python_cmd, "-c", "import app; print('Import OK!')"],
            capture_output=True,
            text=True,
        )
        if result.returncode == 0:
            print("✅ Aplicação pode ser importada!")
        else:
            print("❌ Erro ao importar aplicação:")
            print(result.stderr)
            return
    except Exception as e:
        print(f"❌ Erro no teste de importação: {e}")
        return

    # Iniciar a aplicação
    print("\n🎯 Iniciando o Conecta Aula...")
    print("📍 Acesse: http://127.0.0.1:5000")
    print("🔑 Admin: admin@admin.com / admin123")
    print("\n" + "=" * 50)
    print("Pressione Ctrl+C para parar o servidor")
    print("=" * 50)

    try:
        # Executar a aplicação
        subprocess.run([python_cmd, "app.py"], check=True)
    except KeyboardInterrupt:
        print("\n\n👋 Servidor parado pelo usuário.")
    except Exception as e:
        print(f"\n❌ Erro ao executar a aplicação: {e}")


if __name__ == "__main__":
    main()
