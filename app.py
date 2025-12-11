from flask import Flask, render_template, request, redirect, flash, session
from db import *
import mysql.connector
import os
from werkzeug.security import generate_password_hash, check_password_hash
from config import *  # importando o arquivo config.py


#Acessar as variáveis
secret_key = SECRET_KEY   # variáveis do arquivo config.py
usuario_admin = USUARIO_ADMIN  # variáveis do arquivo config.py
senha_admin = SENHA_ADMIN   # variáveis do arquivo config.py


# Informa o tipo do app
app = Flask(__name__)
app.secret_key = secret_key
app.config['UPLOAD_FOLDER'] = os.path.join(app.root_path, 'static/uploads')

# Configurar pasta de upload
app.config['UPLOAD_FOLDER'] = '/home/joaquim77/mysite/static/uploads'

# ---------------------------
# Página inicial
# ---------------------------
@app.route('/')
def index():
    postagens = listar_post()
    return render_template('index.html', postagens=postagens)

# ---------------------------
# Nova postagem
# ---------------------------
@app.route('/novopost', methods=['GET', 'POST'])
def novopost():
    if request.method == 'GET':
        return redirect('/')
    else:
        if 'idUsuario' not in session:
            flash("Você precisa estar logado para postar.")
            return redirect('/login')

        titulo = request.form['titulo'].strip()
        conteudo = request.form['conteudo'].strip()
        idUsuario = session['idUsuario']

        if not titulo or not conteudo:
            flash("Preencha todos os campos!")
            return redirect('/')

        post = adicionar_post(titulo, conteudo, idUsuario)
        if post:
            flash("Post realizado com sucesso!")
        else:
            flash("ERRO! Falha ao postar!")
        return redirect('/')

# ---------------------------
# Editar post
# ---------------------------
@app.route('/editarpost/<int:idPost>', methods=['GET', 'POST'])
def editarpost(idPost):
    # CORREÇÃO: Usa 'idUsuario' para verificar o login
    if 'idUsuario' not in session or 'admin' in session: 
        flash("Acesso não autorizado.")
        return redirect('/')
    
    # 1. Obter o autor do post de forma segura
    try:
        with conectar() as conexao: 
            cursor = conexao.cursor(dictionary=True)
            # CORREÇÃO: Uso de placeholder (%s) para evitar SQL Injection
            cursor.execute("SELECT idUsuario FROM post WHERE idPost = %s", (idPost,)) 
            autor = cursor.fetchone()
    except mysql.connector.Error as erro:
        print(f"ERRO DE BD! ERRO: {erro}")
        flash("Houve um erro! Tente mais tarde!")
        return redirect('/')

    # 2. Verificar se o post pertence ao usuário logado
    if not autor or autor['idUsuario'] != session.get('idUsuario'):
        print("Tentativa de acessar postagens de outra autoria")
        flash("Você não tem permissão para editar este post.")
        return redirect('/')
        
    if request.method == "GET":
        try:
            with conectar() as conexao:
                cursor = conexao.cursor(dictionary=True)
                cursor.execute("SELECT * FROM post WHERE idPost = %s", (idPost,))
                post = cursor.fetchone()
                postagens = listar_post()
                return render_template('index.html', postagens=postagens, post=post)
        except mysql.connector.Error as erro:
            print(f"ERRO DE BD! ERRO: {erro}")
            flash("Houve um erro! Tente mais tarde!")
            return redirect('/')
        
    elif request.method == "POST":
        titulo = request.form['titulo'].strip()
        conteudo = request.form['conteudo'].strip()

        if not titulo or not conteudo:
            flash("Preencha todos os campos!")
            return redirect(f'/editarpost/{idPost}')
        
        sucesso = atualizar_post(titulo, conteudo, idPost)

        if sucesso:
            flash("Post alterado com sucesso!")
        else:
            flash("Falha ao alterar o post! Tente mais tarde")
        return redirect('/')
# ---------------------------
# Excluir post
# ---------------------------
@app.route('/excluirpost/<int:idPost>')
def excluirpost(idPost):
    if 'idUsuario' not in session and 'admin' not in session:
        flash("Você precisa estar logado para excluir posts.")
        return redirect('/')

    try:
        with conectar() as conexao:
            cursor = conexao.cursor(dictionary=True)

            # Se não for admin, verifica se o post pertence ao usuário
            if 'admin' not in session:
                cursor.execute("SELECT idUsuario FROM post WHERE idPost = %s", (idPost,))
                autor_post = cursor.fetchone()

                if not autor_post or autor_post['idUsuario'] != session.get('idUsuario'):
                    flash("Você não tem permissão para excluir este post.")
                    return redirect('/')

            cursor.execute("DELETE FROM post WHERE idPost = %s", (idPost,))
            conexao.commit()
            flash("Post excluído com sucesso!") 

            if 'admin' in session:
                return redirect('/dashboard')
            else:
                return redirect('/')
        
    except mysql.connector.Error as erro:
        # CORREÇÃO: Remove o conexao.rollback() pois o 'with' já garante a transação ou erro.
        print(f"ERRO DE BD! ERRO: {erro}")
        flash("Ops! Tente novamente mais tarde!")
        return redirect('/')

# ---------------------------
# Login
# ---------------------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == "GET":
        return render_template('login.html')
    
    elif request.method == "POST":
        usuario = request.form['user'].lower().strip()
        senha = request.form['senha'].strip()

        if not usuario or not senha:
            flash("Preencha todos os campos!")
            return redirect('/login')
        
        # Verificar se é o admin
        if usuario == usuario_admin and senha == senha_admin:
            session['admin'] = True
            flash("Login como administrador realizado!")
            return redirect('/dashboard')
        
        # Verificar se é usuário comum
        resultado, usuario_encontrado = verificar_usuario(usuario, senha)
        if resultado:
            if usuario_encontrado['ativo'] == 0:

                flash("Usuário bloqueado! Fale com o adm!")
                return redirect('/login')
            
        # Usuario com senha resetada
            if usuario_encontrado['senha'] == '1234':
                session['idUsuario'] = usuario_encontrado['idUsuario']
                return render_template("nova_senha.html")
            
            session['idUsuario'] = usuario_encontrado['idUsuario']
            session['user'] = usuario_encontrado['user']
            session['foto'] = usuario_encontrado['foto']
            flash("Login realizado com sucesso!")
            return redirect('/')
        else:
            flash("Usuário ou senha incorretos!")
            return redirect('/login')

# ---------------------------
# Dashboard (somente admin)
# ---------------------------
@app.route('/dashboard')
def dashboard():
    if "admin" not in session:
        flash("Acesso restrito ao administrador.")
        return redirect('/')
    
    usuarios = listar_usuarios()
    posts = listar_post()
    total_posts, total_usuarios = totais()
    return render_template('dashboard.html', posts=posts, usuarios=usuarios, total_posts=total_posts, total_usuarios=total_usuarios)

# ---------------------------
# Logout
# ---------------------------
@app.route('/logout')
def logout():
    session.clear()
    flash("Logout realizado com sucesso!")
    return redirect('/')

# ---------------------------
# Cadastro
# ---------------------------
@app.route('/cadastro', methods=['GET', 'POST'])
def cadastro():
    if request.method == 'GET':
        return render_template('cadastro.html')
    
    elif request.method == 'POST':
        nome = request.form['nome'].strip()
        # CORREÇÃO: Remove o .isalnum() para obter a string correta
        usuario = request.form['user'].lower().strip()
        # CORREÇÃO: Remove o .isalnum() para obter a string correta
        senha = request.form['senha'].strip()

        if not nome or not usuario or not senha:
            flash('Preencha todos os campos!')
            return redirect('/cadastro')
        
        senha_hash = generate_password_hash(senha)

        foto = "placeholder.png"
        resultado, erro = adicionar_usuario(nome, usuario, senha_hash, foto)

        if resultado:
            flash("Usuário cadastrado com sucesso!")
            return redirect('/login')
        else:
            if erro.errno == 1062:
                flash("Esse user já existe! Tente outro.")
            else:
                flash("Erro ao cadastrar! Procure o suporte.")
            return redirect('/cadastro')
    
# ---------------------------
# Alterar status
# ---------------------------

@app.route ('/usuario/status/<int:idUsuario>')
def status_usuario(idUsuario):
    # CORREÇÃO: Acesso restrito ao admin
    if 'admin' not in session:
        flash("Acesso restrito.")
        return redirect('/')

    sucesso = alterar_status(idUsuario)

    if sucesso:
        flash('Status alterado com sucesso')
    else:
        flash("Erro na alteração de status")
    return redirect('/dashboard')

# ---------------------------
# EXCLUIR USER
# ---------------------------

@app.route('/usuario/excluir/<int:idUsuario>')
def excluir_usuario(idUsuario):
    # CORREÇÃO: Variável de sessão deve ser 'admin'
    if 'admin' not in session:
        flash("Acesso restrito.")
        return redirect('/dashboard')
    
    sucesso = delete_usuario(idUsuario)

    if sucesso:
        flash("Usuário excluído com sucesso!")
    else:
        flash("Erro na exclusão do usuário!")
        
    return redirect('/dashboard')

# ---------------------------
# ROTA PARA RESETAR SENHA
# ---------------------------

@app.route('/usuario/reset/<int:idUsuario>')
def reset(idUsuario):
    if 'admin' not in session:
        return redirect('/')
    
    sucesso = reset_senha(idUsuario)

    if sucesso:
        flash("Senha resetada com sucesso!")
    else:
        flash("Falha ao resetar a senha")

    return redirect('/dashboard')

# ---------------------------
# NOVA SENHA:
# ---------------------------

@app.route('/usuario/novasenha', methods=['GET', 'POST'])
def novasenha():
    if 'idUsuario' not in session:
        return redirect('/')
    
    if request.method == 'GET':
        return render_template('nova_senha.html')
    
    if request.method == 'POST':
        senha = request.form['senha'].strip()
        confirmacao = request.form['confirmacao'].strip()

        if not senha or not confirmacao:
            flash('Preencha corretamente a senhas!')
            return render_template('nova_senha.html')
        
        if senha != confirmacao:
            flash('As senhas estão diferente!')
            return render_template('nova_senha.html')
        
        if senha == '1234':
            flash('A senha precisa ser alterada!')
            return render_template('nova_senha.html')
        
        senha_hash = generate_password_hash(senha)
        idUsuario = session['idUsuario']
        sucesso = alterar_senha(senha_hash,idUsuario)
        if sucesso:
            # CORREÇÃO: Força o logout completo para exigir o login com a nova senha
            session.clear()
            flash("Senha alterada com sucesso! Faça login com sua nova senha.")
            if 'user' in session:
                return redirect('/perfil')
            
            return redirect('/login')
        
        else:
            flash("Erro no cadastro da nova senha!")
            return render_template('nova_senha.html')

# ---------------------------
# ROTA PERFIL:
# ---------------------------

@app.route('/perfil', methods=['GET', 'POST'])
def perfil():
    if 'user' not in session:
        return redirect('/')

    if request.method == 'GET':
        lista_usuarios = listar_usuarios()
        usuario = None
        for u in lista_usuarios:
            if u['idUsuario'] == session['idUsuario']:
                usuario = u
                break
        
        if not usuario:
            flash("Usuário não encontrado.")
            return redirect('/')

        return render_template(
            'perfil.html',
            nome=usuario['nome'],
            user=usuario['user'],
            foto=usuario['foto']
        )

    if request.method == 'POST':
        nome = request.form['nome'].strip()
        user = request.form['user'].strip()
        foto = request.files.get('foto')  # Evita KeyError
        idUsuario = session['idUsuario']

        # Usa foto atual caso nenhuma nova seja enviada
        nome_foto = session.get('foto', "placeholder.png")

        if not nome or not user:
            flash("Os campos Nome e User não podem estar vazios!")
            return redirect('/perfil')

        if foto and foto.filename:
            extensao = foto.filename.rsplit('.', 1)[-1].lower()
            if extensao not in ('png', 'jpg', 'webp'):
                flash("Extensão inválida! Use .png, .jpg ou .webp.")
                return redirect('/perfil')

            # Lê o arquivo para verificar tamanho
            foto_content = foto.stream.read()
            if len(foto_content) > 2 * 1024 * 1024:  # 2MB
                flash("A foto não pode exceder 2MB!")
                return redirect('/perfil')

            # Reposiciona o ponteiro para o save funcionar
            foto.stream.seek(0)

            # Nome da foto padrão: idUsuario.extensão
            nome_foto = f"{idUsuario}.{extensao}"

        # Edita o banco (atualiza nome, user e nome_foto)
        sucesso = editar_perfil(nome, user, nome_foto, idUsuario)

        if sucesso:
            # Se uma nova foto foi enviada, salva fisicamente no servidor
            if foto and foto.filename:
                caminho_completo = os.path.join(app.config['UPLOAD_FOLDER'], nome_foto)
                foto.save(caminho_completo)  # AQUI está a correção solicitada

                session['foto'] = nome_foto  # Atualiza a sessão

            session['user'] = user  # Atualiza user na sessão

            flash("Dados alterados com sucesso!")
        else:
            flash("Erro ao alterar os dados!")

        return redirect('/perfil')



# Erro 404
@app.errorhandler(404)
def pagina_nao_encontrada(error):
    return render_template('e404.html'), 404

# Erro 500 - Erros internos do servidor 
@app.errorhandler(500)
def pagina_nao_encontrada(error):
    return render_template('e500.html'), 500

# ---------------------------
# Executar o app
# ---------------------------
if __name__ == '__main__':
    app.run(debug=True)