"""
创建知识讲解表的临时脚本
"""
import sqlite3
import uuid
from datetime import datetime

DB_PATH = "/Users/01代码/code/edu/spec-edu5_1/backend/ai_learning.db"

def create_tables():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # 创建 knowledge_explanations 表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS knowledge_explanations (
            id VARCHAR(36) PRIMARY KEY,
            knowledge_point_id VARCHAR(36) NOT NULL,
            title VARCHAR(200),
            summary TEXT,
            content TEXT,
            examples TEXT,
            key_points TEXT,
            sections TEXT,
            estimated_time INTEGER DEFAULT 5,
            view_count INTEGER DEFAULT 0,
            question_count INTEGER DEFAULT 0,
            ai_generated INTEGER DEFAULT 0,
            created_by VARCHAR(36),
            created_at VARCHAR(30),
            updated_at VARCHAR(30),
            FOREIGN KEY (knowledge_point_id) REFERENCES knowledge_points(id) ON DELETE CASCADE,
            FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL,
            UNIQUE(knowledge_point_id)
        )
    ''')
    
    # 创建索引
    cursor.execute('''
        CREATE INDEX IF NOT EXISTS ix_knowledge_explanations_knowledge_point_id 
        ON knowledge_explanations(knowledge_point_id)
    ''')
    
    # 创建 explanation_learning_records 表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS explanation_learning_records (
            id VARCHAR(36) PRIMARY KEY,
            user_id VARCHAR(36) NOT NULL,
            explanation_id VARCHAR(36) NOT NULL,
            progress INTEGER DEFAULT 0,
            time_spent INTEGER DEFAULT 0,
            last_position INTEGER DEFAULT 0,
            status VARCHAR(20) DEFAULT 'not_started',
            completed_at VARCHAR(30),
            created_at VARCHAR(30),
            updated_at VARCHAR(30),
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (explanation_id) REFERENCES knowledge_explanations(id) ON DELETE CASCADE,
            UNIQUE(user_id, explanation_id)
        )
    ''')
    
    # 创建索引
    cursor.execute('''
        CREATE INDEX IF NOT EXISTS ix_explanation_learning_records_user_id 
        ON explanation_learning_records(user_id)
    ''')
    cursor.execute('''
        CREATE INDEX IF NOT EXISTS ix_explanation_learning_records_explanation_id 
        ON explanation_learning_records(explanation_id)
    ''')
    
    conn.commit()
    conn.close()
    print("Tables created successfully!")

if __name__ == "__main__":
    create_tables()
