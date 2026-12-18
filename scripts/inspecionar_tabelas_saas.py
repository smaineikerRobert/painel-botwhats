"""Sonda somente leitura de tabelas propostas, sem imprimir linhas ou credenciais."""

from backend.supabase_client import criar_cliente_supabase


TABELAS = ("empresas", "usuarios_empresas", "planos", "assinaturas",
           "periodos_teste", "cobrancas", "pagamentos", "notificacoes")


def main():
    cliente = criar_cliente_supabase()
    for nome in TABELAS:
        try:
            cliente.table(nome).select("id", head=True).limit(1).execute()
            print(nome + ": acessível ao papel público")
        except Exception as erro:
            codigo = getattr(erro, "code", None)
            print(nome + ": não confirmado (" + str(codigo or type(erro).__name__) + ")")


if __name__ == "__main__":
    main()
