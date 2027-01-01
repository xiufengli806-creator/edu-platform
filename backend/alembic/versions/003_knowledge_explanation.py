"""Knowledge explanation module

Revision ID: 003
Revises: 002
Create Date: 2026-03-13

"""
import uuid
from datetime import datetime
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = '003'
down_revision: Union[str, None] = '002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. 创建 knowledge_explanations 表
    op.create_table(
        'knowledge_explanations',
        sa.Column('id', sa.String(36), nullable=False),
        sa.Column('knowledge_point_id', sa.String(36), nullable=False),
        sa.Column('title', sa.String(200), nullable=True),
        sa.Column('summary', sa.Text(), nullable=True),
        sa.Column('content', sa.Text(), nullable=True),
        sa.Column('examples', sa.JSON(), nullable=True),
        sa.Column('key_points', sa.JSON(), nullable=True),
        sa.Column('sections', sa.JSON(), nullable=True),
        sa.Column('estimated_time', sa.Integer(), nullable=True, server_default='5'),
        sa.Column('view_count', sa.Integer(), nullable=True, server_default='0'),
        sa.Column('question_count', sa.Integer(), nullable=True, server_default='0'),
        sa.Column('ai_generated', sa.Boolean(), nullable=True, server_default='0'),
        sa.Column('created_by', sa.String(36), nullable=True),
        sa.Column('created_at', sa.String(30), nullable=True),
        sa.Column('updated_at', sa.String(30), nullable=True),
        sa.ForeignKeyConstraint(['knowledge_point_id'], ['knowledge_points.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['created_by'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('knowledge_point_id')  # 确保一对一关系
    )
    op.create_index(op.f('ix_knowledge_explanations_knowledge_point_id'), 'knowledge_explanations', ['knowledge_point_id'])
    
    # 2. 创建 explanation_learning_records 表
    op.create_table(
        'explanation_learning_records',
        sa.Column('id', sa.String(36), nullable=False),
        sa.Column('user_id', sa.String(36), nullable=False),
        sa.Column('explanation_id', sa.String(36), nullable=False),
        sa.Column('progress', sa.Integer(), nullable=True, server_default='0'),
        sa.Column('time_spent', sa.Integer(), nullable=True, server_default='0'),
        sa.Column('last_position', sa.Integer(), nullable=True, server_default='0'),
        sa.Column('status', sa.String(20), nullable=True, server_default='not_started'),
        sa.Column('completed_at', sa.String(30), nullable=True),
        sa.Column('created_at', sa.String(30), nullable=True),
        sa.Column('updated_at', sa.String(30), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['explanation_id'], ['knowledge_explanations.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'explanation_id')  # 每个用户对每个讲解只有一条记录
    )
    op.create_index(op.f('ix_explanation_learning_records_user_id'), 'explanation_learning_records', ['user_id'])
    op.create_index(op.f('ix_explanation_learning_records_explanation_id'), 'explanation_learning_records', ['explanation_id'])


def downgrade() -> None:
    # 删除表的顺序与创建相反
    op.drop_index(op.f('ix_explanation_learning_records_explanation_id'), table_name='explanation_learning_records')
    op.drop_index(op.f('ix_explanation_learning_records_user_id'), table_name='explanation_learning_records')
    op.drop_table('explanation_learning_records')
    
    op.drop_index(op.f('ix_knowledge_explanations_knowledge_point_id'), table_name='knowledge_explanations')
    op.drop_table('knowledge_explanations')
