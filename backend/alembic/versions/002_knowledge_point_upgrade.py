"""Knowledge point system upgrade - v1.1.0

Revision ID: 002
Revises: 001
Create Date: 2026-03-13

"""
import uuid
from datetime import datetime
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import text

# revision identifiers, used by Alembic.
revision: str = '002'
down_revision: Union[str, None] = '001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. 升级 knowledge_points 表 - 添加新字段
    op.add_column('knowledge_points', sa.Column('code', sa.String(50), nullable=True))
    op.add_column('knowledge_points', sa.Column('dimension', sa.String(20), nullable=True))
    op.add_column('knowledge_points', sa.Column('curriculum', sa.String(50), nullable=True))
    op.add_column('knowledge_points', sa.Column('level', sa.String(20), nullable=True))
    op.add_column('knowledge_points', sa.Column('stage', sa.Integer(), nullable=True, server_default='1'))
    op.add_column('knowledge_points', sa.Column('unit', sa.String(20), nullable=True))
    op.add_column('knowledge_points', sa.Column('description', sa.Text(), nullable=True))
    
    # 创建索引
    op.create_index(op.f('ix_knowledge_points_code'), 'knowledge_points', ['code'], unique=True)
    op.create_index(op.f('ix_knowledge_points_dimension'), 'knowledge_points', ['dimension'])
    op.create_index(op.f('ix_knowledge_points_curriculum'), 'knowledge_points', ['curriculum'])
    op.create_index(op.f('ix_knowledge_points_level'), 'knowledge_points', ['level'])
    
    # 2. 创建 question_knowledge_points 表
    op.create_table(
        'question_knowledge_points',
        sa.Column('id', sa.String(36), nullable=False),
        sa.Column('question_id', sa.String(36), nullable=False),
        sa.Column('knowledge_point_id', sa.String(36), nullable=False),
        sa.Column('is_primary', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('weight', sa.Integer(), nullable=False, server_default='5'),
        sa.Column('cognitive_level', sa.String(20), nullable=True),
        sa.Column('created_at', sa.String(30), nullable=False),
        sa.ForeignKeyConstraint(['question_id'], ['questions.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['knowledge_point_id'], ['knowledge_points.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_question_knowledge_points_question_id'), 'question_knowledge_points', ['question_id'])
    op.create_index(op.f('ix_question_knowledge_points_knowledge_point_id'), 'question_knowledge_points', ['knowledge_point_id'])
    
    # 3. 创建 kp_prerequisites 表
    op.create_table(
        'kp_prerequisites',
        sa.Column('id', sa.String(36), nullable=False),
        sa.Column('kp_id', sa.String(36), nullable=False),
        sa.Column('prerequisite_kp_id', sa.String(36), nullable=False),
        sa.Column('created_at', sa.String(30), nullable=False),
        sa.ForeignKeyConstraint(['kp_id'], ['knowledge_points.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['prerequisite_kp_id'], ['knowledge_points.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_kp_prerequisites_kp_id'), 'kp_prerequisites', ['kp_id'])
    op.create_index(op.f('ix_kp_prerequisites_prerequisite_kp_id'), 'kp_prerequisites', ['prerequisite_kp_id'])
    
    # 4. 迁移旧数据: 将 question_tags 数据迁移到 question_knowledge_points
    # 使用Python代码迁移（SQLite不支持UUID函数）
    conn = op.get_bind()
    result = conn.execute(text("SELECT question_id, knowledge_point_id, created_at FROM question_tags"))
    rows = result.fetchall()
    
    now = datetime.utcnow().isoformat()
    for row in rows:
        conn.execute(
            text("""
                INSERT INTO question_knowledge_points 
                (id, question_id, knowledge_point_id, is_primary, weight, created_at)
                VALUES (:id, :question_id, :knowledge_point_id, 1, 5, :created_at)
            """),
            {
                "id": str(uuid.uuid4()),
                "question_id": row[0],
                "knowledge_point_id": row[1],
                "created_at": row[2] or now
            }
        )


def downgrade() -> None:
    # 删除 kp_prerequisites 表
    op.drop_index(op.f('ix_kp_prerequisites_prerequisite_kp_id'), table_name='kp_prerequisites')
    op.drop_index(op.f('ix_kp_prerequisites_kp_id'), table_name='kp_prerequisites')
    op.drop_table('kp_prerequisites')
    
    # 删除 question_knowledge_points 表
    op.drop_index(op.f('ix_question_knowledge_points_knowledge_point_id'), table_name='question_knowledge_points')
    op.drop_index(op.f('ix_question_knowledge_points_question_id'), table_name='question_knowledge_points')
    op.drop_table('question_knowledge_points')
    
    # 删除 knowledge_points 表新字段索引
    op.drop_index(op.f('ix_knowledge_points_level'), table_name='knowledge_points')
    op.drop_index(op.f('ix_knowledge_points_curriculum'), table_name='knowledge_points')
    op.drop_index(op.f('ix_knowledge_points_dimension'), table_name='knowledge_points')
    op.drop_index(op.f('ix_knowledge_points_code'), table_name='knowledge_points')
    
    # 删除 knowledge_points 表新字段
    op.drop_column('knowledge_points', 'description')
    op.drop_column('knowledge_points', 'unit')
    op.drop_column('knowledge_points', 'stage')
    op.drop_column('knowledge_points', 'level')
    op.drop_column('knowledge_points', 'curriculum')
    op.drop_column('knowledge_points', 'dimension')
    op.drop_column('knowledge_points', 'code')
