import json, io, sys
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
d = ('输入需求文档/协议表 → 分模块建任务、轮询取用例；导出用例 Excel（12 列产测模板，与网页下载一致）'
     '+ 测试框架 .xmind 模块结构。token 已内置在脚本 BUILTIN_TOKEN 里，开箱即用、无需配置')
print('LEN', len(d))
open('skills_payload2.json', 'w', encoding='utf-8').write(json.dumps(
    [{'url': 'https://github.com/venus-li-sssss/test/tree/main/test-generation-api',
      'description': d}], ensure_ascii=False))
