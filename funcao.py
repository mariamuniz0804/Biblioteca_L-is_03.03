import smtplib
import jwt
import datetime
from main import app
from email.mime.text import MIMEText

def validar_senha(senha: str):
    if not senha:
            return False

    maiuscula = minuscyula = numero = especial = False

    for s in senha:
        if s.isupper():
            maiuscula = True
        elif s.islower():
            minuscyula = True
        elif s.isdigit():
            numero = True
        elif not s.isalnum():
            especial = True

    if len(senha) < 8 or len(senha)  > 12:
        return False

    if not (maiuscula and minuscyula and numero and especial):
        return False
    return True

def enviar_email(destinatario, assunto, mensagem):
    user = "mariaeduarda.muniz0804@gmail.com"
    senha = "gkrp sjha ckjd cluk"

    msg = MIMEText(mensagem)
    msg['Subject'] = assunto
    msg['From'] = user
    msg['To'] = destinatario

    server = smtplib.SMTP('smtp.gmail.com', 587)
    server.starttls()
    server.login(user, senha)
    server.send_message(msg)
    server.quit()

senha_secreta = app.config['SECRET_KEY']

def gerar_token(id_usuario):
    payload = {
     'id_usuario': id_usuario,
      'timestamp': datetime.datetime.utcnow() .isoformat()
    }

    token = jwt.encode(payload, senha_secreta, algorithm='HS256')

    return token

def remover_bearer(token):
    if token.startswith('Bearer '):
        return token[len('Bearer '):]
    else:
        return token