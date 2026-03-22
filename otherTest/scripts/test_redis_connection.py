#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Redis 连接测试脚本
用于验证 Redis 服务器和 Python 客户端是否正常工作
"""

import sys
import time

def test_basic_connection():
    """测试基础连接"""
    print("=" * 60)
    print("🔍 测试 1：基础连接")
    print("=" * 60)
    
    try:
        import redis
        r = redis.Redis(host='localhost', port=6379, db=0, socket_timeout=2)
        
        # 测试 ping
        response = r.ping()
        if response:
            print("✅ Redis 服务器连接成功")
            print(f"   - 主机：localhost")
            print(f"   - 端口：6379")
            print(f"   - 响应：PONG")
            return r
        else:
            print("❌ Redis 服务器无响应")
            return None
            
    except redis.exceptions.ConnectionError as e:
        print("❌ 无法连接到 Redis 服务器")
        print(f"   错误信息：{e}")
        print("\n💡 解决方案：")
        print("   1. 确保 Redis 服务已启动：redis-server --service-start")
        print("   2. 检查防火墙是否阻止 6379 端口")
        print("   3. 确认 Redis 安装路径：C:\\Program Files\\Redis\\")
        return None
    except Exception as e:
        print(f"❌ 连接测试失败：{e}")
        return None


def test_string_operations(r):
    """测试字符串操作"""
    print("\n" + "=" * 60)
    print("🔍 测试 2：字符串操作（SET/GET）")
    print("=" * 60)
    
    try:
        # 设置键值对
        r.set('eve_ai:test_string', 'EVE AI System is running!')
        value = r.get('eve_ai:test_string')
        
        print(f"✅ SET eve_ai:test_string = 'EVE AI System is running!'")
        print(f"✅ GET eve_ai:test_string = '{value.decode('utf-8')}'")
        
        # 测试过期时间
        r.setex('eve_ai:temp_key', 5, 'This will expire in 5 seconds')
        print(f"✅ SETEX eve_ai:temp_key (5 秒后过期)")
        
        temp_value = r.get('eve_ai:temp_key')
        print(f"   当前值：{temp_value.decode('utf-8')}")
        
        print("   等待 6 秒...")
        time.sleep(6)
        
        temp_value = r.get('eve_ai:temp_key')
        if temp_value is None:
            print(f"✅ 过期生效：键已自动删除")
        else:
            print(f"⚠️  键仍然存在（异常）")
        
        # 清理
        r.delete('eve_ai:test_string')
        
        return True
        
    except Exception as e:
        print(f"❌ 字符串操作失败：{e}")
        return False


def test_pubsub(r):
    """测试发布/订阅功能（多 Agent 关键功能）"""
    print("\n" + "=" * 60)
    print("🔍 测试 3：发布/订阅（Pub/Sub）")
    print("=" * 60)
    
    try:
        # 创建发布者和订阅者
        publisher = r.pubsub()
        subscriber = r.pubsub()
        
        # 订阅频道
        subscriber.subscribe('eve_ai:agent_status')
        print("✅ 订阅频道：eve_ai:agent_status")
        
        # 给一点时间让订阅生效
        time.sleep(0.5)
        
        # 发布消息
        message = '{"agent_id": "miner_01", "state": "mining", "timestamp": "2026-03-20T16:30:00Z"}'
        result = publisher.publish('eve_ai:agent_status', message)
        print(f"✅ 发布消息到 eve_ai:agent_status")
        print(f"   订阅者数量：{result}")
        print(f"   消息内容：{message}")
        
        # 接收消息
        subscription_message = subscriber.get_message(timeout=1)
        if subscription_message and subscription_message['type'] == 'message':
            received = subscription_message['data'].decode('utf-8')
            print(f"✅ 收到消息：{received}")
        else:
            print("⚠️  未收到消息（可能是超时）")
        
        # 取消订阅
        subscriber.unsubscribe('eve_ai:agent_status')
        print("✅ 取消订阅")
        
        return True
        
    except Exception as e:
        print(f"❌ Pub/Sub 测试失败：{e}")
        return False


def test_distributed_lock(r):
    """测试分布式锁（多 Agent 防冲突）"""
    print("\n" + "=" * 60)
    print("🔍 测试 4：分布式锁（SETNX）")
    print("=" * 60)
    
    try:
        lock_key = 'eve_ai:lock:mining_target_01'
        
        # Agent A 尝试获取锁
        result_a = r.setnx(lock_key, 'agent_A')
        if result_a:
            print("✅ Agent A 成功获取锁")
            r.expire(lock_key, 10)  # 设置 10 秒过期
            
            # Agent B 尝试获取同一把锁
            result_b = r.setnx(lock_key, 'agent_B')
            if not result_b:
                print("✅ Agent B 获取锁失败（锁已被占用）")
                current_holder = r.get(lock_key).decode('utf-8')
                print(f"   当前持有者：{current_holder}")
            else:
                print("⚠️  Agent B 也获取了锁（异常）")
            
            # 释放锁
            r.delete(lock_key)
            print("✅ Agent A 释放锁")
        else:
            print("⚠️  Agent A 获取锁失败（锁已存在）")
        
        return True
        
    except Exception as e:
        print(f"❌ 分布式锁测试失败：{e}")
        return False


def test_info(r):
    """查看 Redis 服务器信息"""
    print("\n" + "=" * 60)
    print("🔍 测试 5：服务器信息")
    print("=" * 60)
    
    try:
        info = r.info()
        
        print(f"✅ Redis 版本：{info['redis_version']}")
        print(f"   运行模式：{'集群' if info['cluster_enabled'] else '单机'}")
        print(f"   连接数：{info['connected_clients']}")
        print(f"   已用内存：{info['used_memory_human']}")
        print(f"   峰值内存：{info['used_memory_peak_human']}")
        print(f"   运行时间：{info['uptime_in_seconds']} 秒")
        print(f"   处理命令数：{info['total_commands_processed']}")
        
        return True
        
    except Exception as e:
        print(f"❌ 获取服务器信息失败：{e}")
        return False


def main():
    """主函数"""
    print("\n")
    print("╔" + "=" * 58 + "╗")
    print("║" + " " * 15 + "Redis 连接测试工具" + " " * 15 + "║")
    print("╚" + "=" * 58 + "╝")
    print()
    
    # 测试 1：基础连接
    redis_client = test_basic_connection()
    
    if not redis_client:
        print("\n" + "=" * 60)
        print("❌ 基础连接失败，后续测试无法继续")
        print("=" * 60)
        print("\n💡 下一步建议：")
        print("   1. 安装Redis: 运行 scripts\\install_redis_auto.bat")
        print("   2. 查看文档：docs\\Redis 安装指南.md")
        print("   3. 手动启动：redis-server --service-start")
        return 1
    
    # 测试 2：字符串操作
    test2_ok = test_string_operations(redis_client)
    
    # 测试 3：Pub/Sub
    test3_ok = test_pubsub(redis_client)
    
    # 测试 4：分布式锁
    test4_ok = test_distributed_lock(redis_client)
    
    # 测试 5：服务器信息
    test5_ok = test_info(redis_client)
    
    # 总结
    print("\n" + "=" * 60)
    print("📊 测试结果总结")
    print("=" * 60)
    
    tests = [
        ("基础连接", True),
        ("字符串操作", test2_ok),
        ("发布/订阅", test3_ok),
        ("分布式锁", test4_ok),
        ("服务器信息", test5_ok),
    ]
    
    all_passed = all(ok for _, ok in tests)
    
    for name, passed in tests:
        status = "✅" if passed else "❌"
        print(f"{status} {name}")
    
    print("=" * 60)
    
    if all_passed:
        print("\n🎉 所有测试通过！Redis 已就绪，可以运行 EVE AI 系统")
        print("\n下一步：")
        print("1. 启动 LM Studio 并加载 Qwen3-VL 模型")
        print("2. 运行环境验证：python scripts\\test_environment.py")
        print("3. 启动 Agent: python agents\\agent_core.py --id miner_01")
        return 0
    else:
        print("\n⚠️  部分测试失败，请检查 Redis 配置")
        return 1


if __name__ == "__main__":
    sys.exit(main())
