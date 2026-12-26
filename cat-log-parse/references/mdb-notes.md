# KERNEL_MDB.txt 能解什么、不能解什么

## 结论先说

**MDB 是字典，不是解码器。** 它描述"信号叫什么、字段怎么排"，但不说"哪一条二进制记录对应哪个信号"。
那层映射由 CATStudio 的解码引擎按 UE 侧 diag 协议完成。所以：

- 别人"丢个日志 + MDB，AI 就能解析"，看到的是 **CATStudio 解完导出的明文**，不是裸文件。
- 纯脚本能到容器层 + 文本层（见 `icl-format.md`），**字段级信号解码必须回到 CATStudio**。

## 版本必须与固件一一对应

MDB 在固件包的 `DBG\` 目录里：`KERNEL_MDB.txt`（同目录还有 `app.elf` / `app.map` / `kernel.axf` / `kernel.map`）。
**版本错配 = 界面上大量记录显示为未解码/红灯**，这不是"日志坏了"。

CATStudio 里指向它的两处配置（`Exec\Config\CATStudio_GenericTarget_Offline.xml`）：

```xml
<Last_CP_DB_TEXT_PATH>...</Last_CP_DB_TEXT_PATH>
<TXT_CP_DB_PATH_Device0><Path_1>...</Path_1>
```

改之前先备份同目录 xml。

## 分段结构（按字节偏移表自描述，8,017,975 B 样本）

| 段 | 起止偏移 | 内容 |
|---|---|---|
| TxtDbVersion | 0–1 | 文本版本 |
| DbVersion | 519–543 | 含 `7609,57` 之类版本号 |
| EnumValsCmd | 543–6,931 | 命令侧枚举值 |
| EnumValsRes | 6,931–1,078,953 | 响应侧枚举值 |
| Parameters | 1,078,953–1,079,150 | 构建信息：`Build Time` / `PPC Version` / `Release Name` / `Diag` |
| MonitorParams | 1,079,150–1,079,170 | 监控参数 |
| nvm | 1,079,170–2,367,852 | NV 项 |
| EnumsTitle | 2,367,852–2,396,620 | 枚举标题 |
| Enums | 2,396,620–3,934,481 | 枚举定义 |
| Unions | 3,934,481–4,515,924 | 联合体（8,596 行） |
| Signals | 4,515,924–7,931,830 | 结构声明（57,743 行） |
| SignalTable | 7,931,830–8,015,779 | `名称,id,`（3,027 条，id 最大 1,048,582） |
| Groups | 8,015,779–8,017,194 | 分组 |
| UnionIdentifiers | 8,017,194–8,017,975 | 联合体标识 |

行格式：`Signals` / `Unions` 段是 `A,B,C,type,count,typeDetail` 的父子结构声明，例如
`KiMemDebugInfo,,callerAddress,int,1,unsigned long`、`debugInfo,KiGenMemHeader,,,1,KiMemDebugInfo`。

## 为什么对不上（实测结论）

`SignalTable` 的 id 是 `module << 16` 空间（131072 / 196608 …，共 100 个断层），
而 `.icl` 记录里两个候选字段都不合作：

| 候选 | 实测 | 判定 |
|---|---|---|
| 记录头 +22 的 u16 | 全文件 1000 个取值、0–1023 均匀分布 | 通道/流 ID，**不是**消息码 |
| 载荷 +2 的 u16 | 取满 65,536 种取值 | 无索引含义 |

所以用本 skill 解析出的记录**无法**靠 MDB 命名信号。想要字段级内容，只有两条路：
① 用 CATStudio 解码后导出明文再分析；② 拿到 UE 侧 diag 协议文档后自己实现解包。

## MDB 还有用的地方

- 核对**版本是否正确**：`Parameters` 段的 `Build Time` 对固件编译时间。
- 查**信号名/枚举含义**：拿到 CATStudio 导出的报文后用它翻译字段。
- 判断"红灯一片"是版本错配还是日志本身没采到。
