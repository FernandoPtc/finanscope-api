"""Initial v2 schema for a fresh database; user-owned data."""
from alembic import op
import sqlalchemy as sa
revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():

    op.create_table('users',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('username', sa.String(80), nullable=False, unique=True),
        sa.Column('password_hash', sa.String(200), nullable=False))
    op.create_table('auth_sessions',
        sa.Column('token_hash', sa.String(64), primary_key=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False))
    op.create_index('ix_auth_sessions_user_id', 'auth_sessions', ['user_id'])
    op.create_index('ix_auth_sessions_expires_at', 'auth_sessions', ['expires_at'])

    op.create_table('lancamentos',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('data', sa.Date(), nullable=False),
        sa.Column('descricao', sa.String(180), nullable=False),
        sa.Column('valor', sa.Numeric(12, 2), nullable=False),
        sa.Column('tipo', sa.Enum('despesa', 'receita', native_enum=False, length=10), nullable=False),
        sa.Column('categoria', sa.String(80), nullable=False),
        sa.Column('fingerprint', sa.String(64), nullable=False),
        sa.Column('criado_em', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('user_id', 'fingerprint', name='uq_lancamento_usuario_fingerprint'))
    for column in ['id', 'user_id', 'data', 'tipo', 'categoria', 'fingerprint']:
        op.create_index('ix_lancamentos_' + column, 'lancamentos', [column])
    op.create_table('orcamentos',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('ano', sa.Integer(), nullable=False),
        sa.Column('mes', sa.Integer(), nullable=False),
        sa.Column('categoria', sa.String(80), nullable=False),
        sa.Column('limite', sa.Numeric(12, 2), nullable=False),
        sa.Column('criado_em', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('user_id', 'ano', 'mes', 'categoria', name='uq_orcamento_periodo_categoria'))
    for column in ['id', 'user_id', 'ano', 'mes']:
        op.create_index('ix_orcamentos_' + column, 'orcamentos', [column])

def downgrade():
    op.drop_table('orcamentos')
    op.drop_table('lancamentos')
    op.drop_table('auth_sessions')
    op.drop_table('users')
