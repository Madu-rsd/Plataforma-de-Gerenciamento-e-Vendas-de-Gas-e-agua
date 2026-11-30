from django.db import migrations

NOME_INDICE = 'usuarios_user_email_ci_uniq'


def criar_perfis_ausentes(apps, schema_editor):
    """Usuários antigos sem Perfil (ex.: superusuário) passam a ter um."""
    User = apps.get_model('auth', 'User')
    Perfil = apps.get_model('usuarios', 'Perfil')
    for usuario in User.objects.filter(perfil__isnull=True):
        Perfil.objects.create(
            usuario=usuario,
            tipo='administrador' if usuario.is_superuser else 'cliente',
        )


def criar_indice_email_unico(apps, schema_editor):
    """Garante e-mail único (sem diferenciar maiúsculas) também no banco.

    O índice é parcial: e-mails vazios (ex.: superusuário criado sem e-mail)
    não entram na regra.
    """
    if schema_editor.connection.vendor not in ('sqlite', 'postgresql'):
        return  # nos demais bancos, a regra fica apenas na validação do formulário
    User = apps.get_model('auth', 'User')
    tabela = User._meta.db_table
    repetidos = {}
    for email in User.objects.exclude(email='').values_list('email', flat=True):
        repetidos[email.lower()] = repetidos.get(email.lower(), 0) + 1
    duplicados = sorted(e for e, n in repetidos.items() if n > 1)
    if duplicados:
        raise RuntimeError(
            'Existem e-mails duplicados no banco; corrija antes de migrar: '
            + ', '.join(duplicados)
        )
    schema_editor.execute(
        f'CREATE UNIQUE INDEX {NOME_INDICE} ON {tabela} (LOWER(email)) WHERE email <> \'\''
    )


def remover_indice_email_unico(apps, schema_editor):
    if schema_editor.connection.vendor in ('sqlite', 'postgresql'):
        schema_editor.execute(f'DROP INDEX IF EXISTS {NOME_INDICE}')


class Migration(migrations.Migration):

    dependencies = [
        ('auth', '0012_alter_user_first_name_max_length'),
        ('usuarios', '0004_ajustes_auditoria'),
    ]

    operations = [
        migrations.RunPython(criar_perfis_ausentes, migrations.RunPython.noop),
        migrations.RunPython(criar_indice_email_unico, remover_indice_email_unico),
    ]
