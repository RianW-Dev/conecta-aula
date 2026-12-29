# Implantação — Conecta Aula

Este documento descreve a configuração técnica necessária para publicar o MVP. A configuração do serviço de prévia no Render não deve ser tratada como ambiente de produção.

## Variáveis de ambiente

| Variável | Obrigatória | Uso |
|---|---:|---|
| `SECRET_KEY` | Sim | Assinatura das sessões Flask. A aplicação encerra a inicialização em ambiente de produção se a variável estiver ausente. |
| `DATABASE_URL` | Produção | Conexão com PostgreSQL. |
| `INITIAL_ADMIN_EMAIL` | Primeira inicialização | E-mail do administrador inicial. |
| `INITIAL_ADMIN_PASSWORD` | Primeira inicialização | Senha inicial com pelo menos 12 caracteres. |
| `INITIAL_ADMIN_NAME` | Não | Nome exibido do administrador inicial. |
| `RATELIMIT_STORAGE_URL` | Produção | Redis para compartilhar limites entre processos/instâncias. |
| `CONECTA_PRIVATE_UPLOAD_PATH` | Produção | Diretório privado e persistente para currículos. |

Não coloque segredos no código, no README ou em arquivos versionados. Use o gerenciador de variáveis/segredos da plataforma de hospedagem.

## Banco de dados

A aplicação usa SQLite local quando `DATABASE_URL` não está definida. Para produção, use PostgreSQL gerenciado e persistente.

A inicialização usa `db.create_all()` para criar tabelas ausentes e executa pequenas migrações de compatibilidade da tabela de professores. Isso ainda não substitui um sistema formal de migrações versionadas. Antes de grandes alterações de schema, faça backup e planeje a migração.

## Armazenamento de currículos

Os currículos ficam fora de `static`, por padrão em `private_uploads/curriculos`. O acesso é feito pela rota autenticada/autorizada `/curriculos/<teacher_id>`.

Em produção, configure `CONECTA_PRIVATE_UPLOAD_PATH` para um disco persistente que não seja servido diretamente pelo servidor web. A aplicação move arquivos legados de `static/curriculos` para o novo diretório durante a inicialização, quando encontra essa pasta.

O armazenamento privado padrão no diretório do projeto não é durável em plataformas com filesystem efêmero. Configure o armazenamento persistente antes de receber currículos reais.

Fotos de perfil aceitam PNG/JPEG e ficam em `static/profile_pics`, pois são imagens exibidas nos perfis.

## Rate limiting

Sem `RATELIMIT_STORAGE_URL`, o Flask-Limiter usa memória local. Isso pode servir para desenvolvimento ou prévia de uma instância, mas não compartilha contadores entre processos e não é adequado para uma implantação escalada.

Configure Redis em produção. Não exponha o Redis diretamente à internet.

## Servidor e Render

O serviço web usa Gunicorn. Comando de inicialização utilizado pelo serviço de prévia:

```bash
gunicorn app:app --bind 0.0.0.0:$PORT --workers 1 --threads 4 --timeout 120
```

Build:

```bash
pip install -r requirements.txt
```

A versão Python para o Render está indicada em `runtime.txt`.

## Currículos legados

A inicialização tenta mover arquivos encontrados em `static/curriculos` para o armazenamento privado. Antes da primeira implantação com dados reais:

1. faça um backup do diretório antigo;
2. configure `CONECTA_PRIVATE_UPLOAD_PATH` em volume persistente;
3. execute a implantação;
4. confirme que os currículos aparecem apenas pela rota autorizada;
5. mantenha o backup até validar a migração.

## Checklist antes de produção

- [ ] Revisar e preencher os dados legais do responsável pela plataforma nos Termos e na Política de Privacidade.
- [ ] Configurar `SECRET_KEY`, PostgreSQL e Redis.
- [ ] Configurar armazenamento persistente privado para currículos.
- [ ] Configurar backup e rotina de restauração do banco e documentos.
- [ ] Definir processo de recuperação de conta; a recuperação automática por e-mail está desativada.
- [ ] Testar autenticação, permissões, CSRF, uploads e downloads com dados não fictícios.
- [ ] Fazer revisão de segurança externa e teste de invasão antes de receber dados reais.
- [ ] Configurar monitoramento, alertas e resposta a incidentes.
- [ ] Definir prazos de retenção, processo de exclusão e canal do titular de dados.
- [ ] Revisar a implantação real e não usar credenciais da prévia local.

## Funcionalidades ainda não disponíveis

Não há envio automático de e-mails para recuperação de senha, cobrança, checkout ou assinatura automática. A página institucional apresenta um piloto e planos em validação.
