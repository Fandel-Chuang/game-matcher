#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试运行器
提供统一的测试执行入口
"""

import unittest
import sys
import os
import argparse
from pathlib import Path

# 添加src目录到路径
src_path = Path(__file__).parent / 'src'
sys.path.insert(0, str(src_path))


def discover_tests(test_type='all'):
    """发现测试用例"""
    test_dir = Path(__file__).parent / 'tests'

    if test_type == 'unit':
        suite = unittest.TestLoader().discover(str(test_dir / 'unit'), pattern='test_*.py')
    elif test_type == 'golden':
        suite = unittest.TestLoader().discover(str(test_dir / 'golden'), pattern='test_*.py')
    elif test_type == 'benchmark':
        suite = unittest.TestLoader().discover(str(test_dir / 'benchmark'), pattern='test_*.py')
    else:  # all
        unit_suite = unittest.TestLoader().discover(str(test_dir / 'unit'), pattern='test_*.py')
        golden_suite = unittest.TestLoader().discover(str(test_dir / 'golden'), pattern='test_*.py')
        benchmark_suite = unittest.TestLoader().discover(str(test_dir / 'benchmark'), pattern='test_*.py')

        suite = unittest.TestSuite()
        suite.addTest(unit_suite)
        suite.addTest(golden_suite)
        suite.addTest(benchmark_suite)

    return suite


def run_tests(test_type='all', verbosity=2):
    """运行测试"""
    print(f"运行 {test_type} 测试...")
    print("=" * 60)

    suite = discover_tests(test_type)
    runner = unittest.TextTestRunner(verbosity=verbosity, buffer=True)
    result = runner.run(suite)

    print("\n" + "=" * 60)
    print(f"测试结果总结:")
    print(f"   运行测试数: {result.testsRun}")
    print(f"   成功: {result.testsRun - len(result.failures) - len(result.errors)}")
    print(f"   失败: {len(result.failures)}")
    print(f"   错误: {len(result.errors)}")

    if result.failures:
        print(f"\n失败的测试:")
        for test, traceback in result.failures:
            print(f"   - {test}")

    if result.errors:
        print(f"\n错误的测试:")
        for test, traceback in result.errors:
            print(f"   - {test}")

    success_rate = (result.testsRun - len(result.failures) - len(result.errors)) / result.testsRun * 100
    print(f"\n总体成功率: {success_rate:.1f}%")

    return result.wasSuccessful()


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='游戏匹配系统测试运行器')
    parser.add_argument(
        '--type',
        choices=['unit', 'golden', 'benchmark', 'all'],
        default='all',
        help='测试类型 (默认: all)'
    )
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='详细输出'
    )

    args = parser.parse_args()

    verbosity = 2 if args.verbose else 1
    success = run_tests(args.type, verbosity)

    if success:
        print(f"\n所有 {args.type} 测试通过!")
        sys.exit(0)
    else:
        print(f"\n部分 {args.type} 测试失败!")
        sys.exit(1)


if __name__ == '__main__':
    main()