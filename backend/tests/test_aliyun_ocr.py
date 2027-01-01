"""
测试阿里云OCR服务连接
验证凭证配置是否正确
支持测试各个教育场景API
"""
import asyncio
import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.ocr_services.aliyun_adapter import AliyunOCRAdapter
from app.core.config import settings


async def test_basic_connection():
    """测试基本连接"""
    print("\n" + "=" * 50)
    print("阿里云OCR服务连接测试")
    print("=" * 50)
    
    # 打印配置信息
    print(f"\n📋 配置信息:")
    print(f"   AccessKey ID: {settings.ALIYUN_ACCESS_KEY_ID[:8]}***{settings.ALIYUN_ACCESS_KEY_ID[-4:]}")
    print(f"   AccessKey Secret: {'*' * 20}")
    print(f"   Endpoint: {settings.ALIYUN_OCR_ENDPOINT}")
    
    # 创建适配器
    adapter = AliyunOCRAdapter()
    
    # 健康检查
    print(f"\n🔍 健康检查...")
    is_healthy = await adapter.health_check()
    print(f"   状态: {'✅ 正常' if is_healthy else '❌ 异常'}")
    
    return adapter, is_healthy


async def test_with_sample_image(adapter: AliyunOCRAdapter):
    """使用模拟图片测试"""
    print(f"\n🧪 创建测试图片...")
    # 创建一个100x100的白色PNG图片
    from PIL import Image
    import io
    
    # 创建白色背景图片
    img = Image.new('RGB', (100, 100), color='white')
    # 添加一些黑色文字模拟试卷
    from PIL import ImageDraw
    draw = ImageDraw.Draw(img)
    draw.text((10, 10), "1. A", fill='black')
    draw.text((10, 30), "2. B", fill='black')
    draw.text((10, 50), "3. C", fill='black')
    
    # 转换为bytes
    buffer = io.BytesIO()
    img.save(buffer, format='PNG')
    test_image = buffer.getvalue()
    print(f"   测试图片大小: {len(test_image)} bytes, 尺寸: 100x100")
    
    # 测试API调用（使用精细结构化切题API）
    print(f"\n📡 测试API调用 (RecognizeEduPaperStructed)...")
    try:
        result = await adapter.recognize_paper_structured(test_image)
        print(f"   调用成功: {result.success}")
        if result.success:
            print(f"   ✅ API连接正常！")
        else:
            print(f"   ❌ 识别失败: {result.error_message}")
    except Exception as e:
        print(f"   ❌ 调用失败: {str(e)}")


async def test_with_real_image(adapter: AliyunOCRAdapter, image_path: str, api_type: str = "structured"):
    """使用真实图片测试
    
    Args:
        adapter: OCR适配器
        image_path: 图片路径
        api_type: API类型 (formula/oral/paper/structured)
    """
    print(f"\n" + "=" * 50)
    print(f"测试真实图片: {image_path}")
    print(f"API类型: {api_type}")
    print("=" * 50)
    
    if not os.path.exists(image_path):
        print(f"❌ 图片不存在: {image_path}")
        return
    
    with open(image_path, 'rb') as f:
        image_data = f.read()
    
    print(f"图片大小: {len(image_data)} bytes")
    
    try:
        if api_type == "formula":
            print("\n📡 调用 RecognizeEduFormula (数学公式识别)...")
            result = await adapter.recognize_formula(image_data)
            if result.success:
                print(f"✅ 识别成功!")
                print(f"   LaTeX公式: {result.text}")
            else:
                print(f"❌ 识别失败: {result.error_message}")
                
        elif api_type == "oral":
            print("\n📡 调用 RecognizeEduOralCalculation (口算判题)...")
            result = await adapter.recognize_oral_calculation(image_data)
            if result.success:
                print(f"✅ 识别成功! 共 {len(result.answers)} 道题")
                for ans in result.answers:
                    print(f"   第{ans.question_number}题: {ans.raw_text} -> {ans.answer}")
            else:
                print(f"❌ 识别失败: {result.error_message}")
                
        elif api_type == "paper":
            print("\n📡 调用 RecognizeEduPaperOcr (整页试卷识别)...")
            result = await adapter.recognize_paper(image_data, {"image_type": "photo"})
            if result.success:
                print(f"✅ 识别成功!")
                print(f"   图片尺寸: {result.width}x{result.height}")
                print(f"   文字块数量: {len(result.elements)}")
                print(f"   内容预览: {result.content[:200]}...")
            else:
                print(f"❌ 识别失败: {result.error_message}")
                
        elif api_type == "structured":
            print("\n📡 调用 RecognizeEduPaperStructed (精细结构化切题)...")
            result = await adapter.recognize_paper_structured(image_data)
            if result.success:
                print(f"✅ 识别成功! 共 {len(result.questions)} 道题")
                for q in result.questions:
                    print(f"\n   第{q.question_number}题 ({q.question_type}):")
                    print(f"   题干: {q.question_text[:100]}...")
                    if q.options:
                        print(f"   选项: {q.options}")
            else:
                print(f"❌ 识别失败: {result.error_message}")
        
        else:
            print(f"❌ 未知的API类型: {api_type}")
            print("   支持的类型: formula, oral, paper, structured")
            
    except Exception as e:
        print(f"❌ 调用失败: {str(e)}")
        import traceback
        traceback.print_exc()


async def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="阿里云OCR测试工具")
    parser.add_argument("--image", "-i", help="真实图片路径")
    parser.add_argument("--api", "-a", default="structured", 
                        choices=["formula", "oral", "paper", "structured"],
                        help="API类型 (默认: structured)")
    
    args = parser.parse_args()
    
    # 基本连接测试
    adapter, is_healthy = await test_basic_connection()
    
    if not is_healthy:
        print("\n❌ OCR服务不可用，请检查凭证配置")
        return
    
    # 测试
    if args.image:
        await test_with_real_image(adapter, args.image, args.api)
    else:
        await test_with_sample_image(adapter)
    
    # 关闭连接
    await adapter.close()
    
    print("\n" + "=" * 50)
    print("测试完成")
    print("=" * 50)


if __name__ == "__main__":
    asyncio.run(main())
