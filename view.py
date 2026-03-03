import os
from tokenize import generate_tokens

from flask import Flask, jsonify, request, Response
from funcao import validar_senha, enviar_email, gerar_token, remover_bearer, senha_secreta, gerar_token
from flask_bcrypt import generate_password_hash, check_password_hash
from fpdf import FPDF
from flask import send_file
from main import app, con
import pygal
import jwt
import smtplib
from email.mime.text import MIMEText
import threading


if not os.path.exists(app.config['UPLOAD_FOLDER']):
    os.makedirs(app.config['UPLOAD_FOLDER'])


@app.route('/grafico')
def grafico():
    cur = con.cursor()
    cur.execute("""SELECT ano_publicacao, count(*) 
                FROM livro 
                GROUP BY ano_publicacao
                ORDER BY ano_publicacao
        """)
    resultado = cur.fetchall()
    cur.close()
    grafico = pygal.Bar()
    grafico.title = 'Quantidade de Livros por Ano de Publicação'

    for i in resultado:
        grafico.add(str(i[0]), i[1])
    return Response(grafico.render(), mimetype='image/svg+xml')





@app.route('/listar_livros', methods=['GET'])
def listar_livros():
    token = request.headers.get('Authorization')
    if not token:
        return jsonify({"mensagens": "Token de autenticação necessário"}),401

    token = remover_bearer(token)

    try:
        payload = jwt.decode(token,senha_secreta, algorithms=['HS256'])
        id_usuario = payload['id_usuario']
    except jwt.ExpiredSignatureError:
        return jsonify({"mensagem": "Token Expirado"}), 401
    except jwt.InvalidTokenError:
        return jsonify({"mensagem": "Token invalido"}), 401


    try:
        cur = con.cursor()
        cur.execute('select id_livro, titulo, autor, ano_publicacao from livro')
        livros = cur.fetchall()

        livros_lista = []
        for livro in livros:
            livros_lista.append({
                'id_livro': livro[0],
                'titulo': livro[1],
                'autor': livro[2],
                'ano_publicacao': livro[3]
            })

        return jsonify(mensagem= "Lista de livros", livros=livros_lista)
    except Exception as e:
        return jsonify({"message": "Erro ao consultar o banco de dados: {e}"}), 500
    finally:
        cur.close()


@app.route('/criar_livro', methods=['POST'])
def criar_livro():

    try:

        titulo = request.form.get('titulo')
        autor = request.form.get('autor')
        ano_publicacao = request.form.get('ano_publicacao')
        imagem = request.files.get('imagem')

        cur = con.cursor()

        cur.execute('select 1 from livro where titulo = ?', (titulo,))
        if cur.fetchone():
            return jsonify({"message": "Livro já cadastrado"}), 400

        cur.execute('insert into livro (titulo, autor, ano_publicacao) '
                    'values (?, ?, ?)  RETURNING id_livro',
                    (titulo, autor, ano_publicacao))

        codigo_livro = cur.fetchone()[0]
        con.commit()

        caminho_imagem = None

        if imagem:
            nome_imagem = f"{codigo_livro}.jpg"
            caminho_imagem_destino = os.path.join(app.config['UPLOAD_FOLDER'], "Livros")
            os.makedirs(caminho_imagem_destino, exist_ok=True)
            caminho_imagem = os.path.join(caminho_imagem_destino, nome_imagem)
            imagem.save(caminho_imagem)


        return jsonify({"message": "Livro criado com sucesso",
                'livro': {
                "titulo": titulo,
                "autor": autor,
                "ano_publicacao": ano_publicacao
        }
        }), 201

    except Exception as e:
        return jsonify({"message": "Erro cadastrar o livro:"}), 500
    finally:
        cur.close()

@app.route('/editar_livro/<int:id>', methods=['PUT'])
def editar_livro(id):
    cur = con.cursor()
    cur.execute("select id_livro, titulo, autor, ano_publicacao from livro where id_livro = ?", (id,))
    tem_livro = cur.fetchone()

    if not tem_livro:
        cur.close()
        return jsonify({"message": "Livro não encontrado"}), 404
    dados = request.get_json()
    titulo = dados.get('titulo')
    autor = dados.get('autor')
    ano_publicacao = dados.get('ano_publicacao')

    cur.execute("update livro set titulo = ?, autor = ?, ano_publicacao = ? where id_livro = ?",(titulo, autor, ano_publicacao, id))

    con.commit()
    cur.close()

    return jsonify({"message": "Livro atualizado com sucesso",
                    "livro": {
                        "id_livro": id,
                        "titulo": titulo,
                        "autor": autor,
                        "ano_publicacao": ano_publicacao
                    }
                    })

@app.route('/deletar_livro/<int:id>', methods=['DELETE'])
def deletar_livro(id):
    cur = con.cursor()

    cur.execute('select id_livro from livro where id_livro = ?', (id,))

    if not cur.fetchone():
        cur.close()
        return jsonify({"error": "Livro não encontrado"}), 404

    cur.execute("delete from livro where id_livro = ?", (id,))
    con.commit()
    cur.close()

    return jsonify({"message": "Livro deletado com sucesso", 'id_livro':id})




@app.route('/listar_usuario', methods=['GET'])
def listar_usuario():
    try:
        cur = con.cursor()
        cur.execute('select id_usuario, usuario, senha from usuario')
        usuarios = cur.fetchall()

        usuarios_lista = []
        for usuario in usuarios:
            usuarios_lista.append({
                'id_usuario': usuario[0],
                'usuario': usuario[1],
                'senha': usuario[2],

            })

        return jsonify(mensagem= "Lista de usuários", usuarios=usuarios_lista)
    except Exception as e:
        return jsonify({"message": "Erro ao consultar o banco de dados: {e}"}), 500
    finally:
        cur.close()




@app.route('/criar_usuario', methods=['POST'])
def criar_usuario():
    try:
        dados = request.get_json()
        usuario = dados.get('usuario')
        senha = dados.get('senha')
        cur = con.cursor()
        validado = validar_senha(senha)

        cur.execute('select 1 from usuario where usuario = ?', (usuario,))
        if cur.fetchone():
            return jsonify({"error": "Usuário já cadastrado"}), 400

        if not validado:
            return jsonify({"error": "Senha não atende aos critérios de segurança"}), 400


        senha_hash = generate_password_hash(senha).decode('utf-8')
        cur.execute('insert into usuario (usuario, senha ) values (?, ?)',
                    (usuario, senha_hash))

        con.commit()
        return jsonify({"message": "Usuário cadastrado com sucesso",
                    'usuario': {
                        "usuario": usuario,

        }
        }), 201

    except Exception as e:
        return jsonify({"message": "Erro ao cadastrar o usuário: {e}"}), 500
    finally:
        cur.close()


@app.route('/login', methods=['POST'])
def login():
    try:
        dados = request.get_json()
        usuario = dados.get('usuario')
        senha = dados.get('senha')

        cur = con.cursor()
        cur.execute('select senha, id_usuario from usuario where usuario = ?', (usuario,))
        resultado = cur.fetchone()

        if not resultado:
            return jsonify({"error": "Usuário não encontrado"}), 404

        senha_hash = resultado[0]
        id_usuario = resultado[1]

        if check_password_hash(senha_hash, senha):
            token = gerar_token(id_usuario)

            return jsonify({"message": "Login bem-sucedido", 'token': token}), 200
        else:
            return jsonify({"error": "Senha incorreta"}), 401

    except Exception as e:
        return jsonify({"message": "Erro ao processar o login: {e}"}), 500
    finally:
        cur.close()


@app.route('/editar_usuario/<int:id>', methods=['PUT'])
def editar_usuario(id):
    cur = con.cursor()
    cur.execute("select id_usuario, usuario, senha from usuario where id_usuario = ?", (id,))
    tem_usuario = cur.fetchone()

    if not tem_usuario:
        cur.close()
        return jsonify({"message": "Usuário não encontrado"}), 404
    dados = request.get_json()
    usuario = dados.get('usuario')
    senha = dados.get('senha')

    cur.execute("update usuario set usuario = ?, senha = ? where id_usuario = ?", (usuario, senha, id))

    con.commit()
    cur.close()

    return jsonify({"message": "Usuário atualizado com sucesso",
                    "usuario": {
                        "id_usuario": id,
                        "usuario": usuario,
                        "senha": senha
                    }
                    })

@app.route('/deletar_usuario/<int:id>', methods=['DELETE'])
def deletar_usuario(id):
    cur = con.cursor()

    cur.execute('select id_usuario from usuario where id_usuario= ?', (id,))

    if not cur.fetchone():
        cur.close()
        return jsonify({"error": "Usuário não encontrado"}), 404

    cur.execute("delete from usuario where id_usuario = ?", (id,))
    con.commit()
    cur.close()

    return jsonify({"message": "Usuário deletado com sucesso", 'id_usuario':id})




@app.route('/gerar_relatorio/', methods=['GET'])
def gerar_relatorio():
    cursor = con.cursor()
    cursor.execute("SELECT id_livro, titulo, autor, ano_publicacao FROM livro")
    livro = cursor.fetchall()
    cursor.close()

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Arial", style='B', size=16)
    pdf.cell(200, 10, "Relatorio de Livros", ln=True, align='C')

    pdf.ln(5)  # Espaço entre o título e a linha
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())  # Linha abaixo do título
    pdf.ln(5)  # Espaço após a linha

    pdf.set_font("Arial", size=12)
    for livro in livro:
        pdf.cell(200, 10, f"ID: {livro[0]} - {livro[1]} - {livro[2]} - {livro[3]}", ln=True)

    contador_livro = len(livro)
    pdf.ln(10)  # Espaço antes do contador
    pdf.set_font("Arial", style='B', size=12)
    pdf.cell(200, 10, f"Total de livros cadastrados: {contador_livro}", ln=True, align='C'
        )

    pdf_path = "relatorio_livros.pdf"
    pdf.output(pdf_path)

    return send_file(
        pdf_path,
        as_attachment=True,
        mimetype='application/pdf'
    )

@app.route('/enviando_email', methods=['POST'])
def enviando_email():
    dados = request.json
    assunto = dados.get('subject')
    mensagem = dados.get('message')
    destinatario = dados.get('to')

    thread = threading.Thread(target=enviar_email, args=(destinatario, assunto, mensagem))

    thread.start()

    return jsonify({"message": "Email foi enviado com sucesso"}), 200














