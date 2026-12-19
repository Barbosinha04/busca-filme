# Publicar o Busca Filme

Troque `meusite.com.br` pelo seu domínio e `IP` pelo endereço do servidor.

## 1. Contratar

- **Domínio:** registre em https://registro.br (pede CPF). Ative a verificação em duas etapas na conta.
- **VPS:** Ubuntu **24.04**, x86 (não ARM), **4 GB de RAM** ou mais, 2 vCPUs, 40 GB de disco. Prefira um datacenter
  no Brasil. Ative a verificação em duas etapas também nessa conta.

## 2. Chave SSH (no seu PC, PowerShell)

```powershell
ssh-keygen -t ed25519          # aceite o caminho sugerido e crie uma senha para a chave
Get-Content $HOME\.ssh\id_ed25519.pub
```

Cadastre a linha que aparece (`ssh-ed25519 ...`) no painel do VPS, ao criar o servidor.
Nunca envie a ninguém o arquivo sem `.pub`.

## 3. DNS

No Registro.br, abra o domínio → DNS → configurar zona, e crie:

| Nome | Tipo | Valor |
|---|---|---|
| (vazio) | A | IP do servidor |
| `www` | A | IP do servidor |

Não crie registro `AAAA` (IPv6): o Docker esconderia o IP dos visitantes, e o limite de tentativas valeria para todos juntos.

Confira com `nslookup meusite.com.br` e `nslookup www.meusite.com.br`. Só siga para o passo 6 quando os dois mostrarem o IP.

## 4. Proteger o servidor (uma vez)

```powershell
cd CAMINHO\DO\PROJETO
scp deploy\servidor.sh root@IP:/root/
ssh root@IP "bash /root/servidor.sh"
```

Sem fechar essa janela, confira em outra que `ssh deploy@IP` funciona. A partir daí, `root` e senha não entram mais por SSH.

## 5. Enviar

```powershell
backend\.venv\Scripts\python deploy\empacotar.py
scp deploy\pacote\busca_filme.tar deploy@IP:
```

## 6. Publicar

```powershell
ssh deploy@IP
```

Já dentro do servidor:

```bash
tar -xf busca_filme.tar && rm busca_filme.tar
bash busca_filme/deploy/instalar.sh        # pede o domínio e a chave do TMDB
cd busca_filme/deploy
docker compose exec app python -m scripts.create_admin --username SEU_USUARIO
```

Use no admin uma senha nova e longa, e um usuário diferente de `admin`. Na primeira vez o servidor baixa o modelo da
busca (~1 GB); até terminar, a busca funciona só por título.

## 7. Conferir

- https://meusite.com.br abre com cadeado, e `http://` e `www.` redirecionam para ele
- busca, pôsteres e login do painel funcionam
- https://www.ssllabs.com/ssltest e https://securityheaders.com dão boa nota

## Atualizar o site

```powershell
backend\.venv\Scripts\python deploy\empacotar.py --so-codigo
scp deploy\pacote\busca_filme.tar deploy@IP:
ssh deploy@IP "tar -xf busca_filme.tar && rm busca_filme.tar && bash busca_filme/deploy/instalar.sh"
```

O banco, as imagens e os segredos do servidor são mantidos. Rode isso ao menos uma vez por mês, mesmo sem mudanças,
depois de `docker compose pull` em `busca_filme/deploy`, para receber correções de segurança das imagens.

## Backup

Todo dia às 3h, em `~/backups` no servidor (14 dias). Copie para o seu PC de vez em quando, porque um backup só no próprio servidor
se perde junto com ele:

```powershell
scp -r deploy@IP:backups .
```

Restaurar (apaga os dados atuais do banco):

```bash
cd ~/busca_filme/deploy
docker compose stop app
docker compose exec -T db pg_restore -U busca -d busca_filme --clean --if-exists --no-owner --single-transaction < ~/backups/ARQUIVO.dump
docker compose start app
```

## Problemas

```bash
cd ~/busca_filme/deploy
docker compose ps
docker compose logs --tail 100 app      # ou caddy, ou db
```

Sem cadeado: quase sempre é DNS ainda não propagado, ou as portas 80/443 bloqueadas no firewall do painel do VPS.
