# Skills Runner

从手机远程触发 Claude Code Skills，通过 GitHub Actions + DeepSeek API 执行。

## 本地测试

```bash
pip install -r requirements.txt
set DEEPSEEK_API_KEY=sk-your-key
python scripts/call_deepseek.py --skill gev-tracker
```

## 首次配置

1. 在 GitHub 上创建私有仓库 `skills-runner`
2. Settings → Secrets → 添加 `DEEPSEEK_API_KEY`
3. 推送代码:
```bash
cd skills-runner
git init
git add -A
git commit -m "init"
git remote add origin git@github.com:<your-username>/skills-runner.git
git push -u origin main
```

## 手机触发

1. 打开 GitHub App
2. 进入仓库 → Actions
3. 点 "Run Skill" workflow
4. 选择 skill → 输入额外指令(可选) → Run
5. 等待30-90秒 → 查看结果
