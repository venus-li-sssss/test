# 内部 SVN 目录结构（ODM 库）

> 抓取时间：2026-12-31，基于 r66772。目录会随项目推进变化，**要精确/最新内容用
> `svn_ops.py ls <路径>` / `tree <路径> --depth N` 现查**，本文只当地图用。

## 仓库总览

```
https://192.168.25.180/svn/ODM
├── trunk/                    空（建仓遗留，别用）
├── tags/                     空（同上）
└── branches/
    ├── 国内项目/              QDC501、QDC502、QDC503-GL、QDC505-GL、QDC506-GL、QDM508-CN
    ├── 海外项目/              QDE011-GL、QDE013-GL、QDM001
    ├── 部门共享/              MD备份区、SOP、SOW、表单、项目周报
    └── 软测/               ★ 软测二科主工作区（skill 预设别名「软测」）
        ├── 01_OrganizationalLevel/     组织级体系文件库
        └── 02_Project Level/           项目级（别名「项目」）
            ├── 01_MOB/             ★ 移动项目（别名「mob」）：121 个条目
            ├── 02_COB/             车载/板卡项目：~98 个条目
            ├── 03_EMS/             暂未启用
            └── 04_外协外购/         暂未启用
```

## 软测/01_OrganizationalLevel（组织级，体系文件与知识库）

```
01_OrganizationalLevel/
├── 01_TestingDocumentsGuidance/   测试体系文件 10 项：
│     01_TestPlan / 02_TestDesign / 03_TestMonitor / 04_TestReport / 05_TestMeasurement
│     06_TeamManagement / 07_TestExtension / 08_ConfigurationManagement
│     09_TestProcess / 10_InternalDocument
├── 02_TestCaseLibrary/            用例库：01_IndustryCase / 02_MOB / 03_COB
├── 03_TrainingLibrary/            培训：课程计划 / 培训文档 / 内刊 / 审核报告
├── 04_ResourceLibrary/            01_TestTools（测试工具）/ 02_AssetStatistics（资产统计）
├── 05_MeasurementRepository/      度量库：01_ODM / 03_LTE_Smart
├── 06_RiskRepository/             01_RiskTrackingTable / 02_MeetingMinutes
├── 07_ExperienceRepository/       经验案例库（0001_xxx、0002_xxx 编号问题案例）
├── 08_Opinioncollectionlibrary/   01_DepartmentalCultureConstruction
└── 09_ConfigurationManagementLibrary/  01_SharedConfiguration / 02_SVN
```

## 项目模板（所有项目目录统一，QDM559 / QDM562 实测一致）

```
<项目名>/                        例：01_MOB/QDM559
├── 01_ProjectPlan/
│   ├── 01_SoftwareFunctionalTestingPlan/   功能测试计划（+ 软件功能测试计划评审报告/）
│   ├── 02_SoftwareStressTestingPlan/       压力测试计划
│   └── 03_OtherTestingPlans/
├── 02_RequirementManagement/
│   └── 01_RequirementTraceabilityMatrix/   需求追踪矩阵
├── 03_ProjectTest/
│   ├── 01_SystemTestingUseCase/            系统测试用例（+ 项目符合度评审报告/）
│   └── 02_SoftwareTestingReport/      ★★ 测试报告归档（别名「报告」= QDM559 的这里）
│       ├── 专项功能验证报告/
│       ├── 专项压力测试报告/
│       ├── 对外测试报告/
│       ├── 版本测试报告/              ← 版本系统测试报告放这里
│       ├── 认证版本测试报告/
│       └── 详细用例遍历报告/
└── 04_ProjectManagement/
    ├── 01_MeasurementManagement/
    └── 02_BugManagement/
```

任意项目的报告目录速达（两个写法等价）：

```bat
%SV% co "mob/QDM559/03_ProjectTest/02_SoftwareTestingReport" --local 报告
%SV% proj QDM559 --sub 03_ProjectTest/02_SoftwareTestingReport
```

## 01_MOB 项目清单（121 个，2026-12-31）

**公共/分组目录**：`00_Communal`（01_ProjectMonitoring / 02_TestManagement /
03_ProjectConfirmation / 04_ProjectAccumulation）、`01_FWA`（43 个 FWA 项目）、
`02_Aiot`（QDC017、QDC018、QDC546、QDC593、QDM140、QDM557）

**直属项目**（项目名即目录名，套用上面的项目模板）：

```
QDC: QDC004 QDC005 QDC019 QDC535 QDC538 QDC539 QDC555 QDC557 QDC563 QDC567
     QDC570 QDC575 QDC578 QDC590 QDC596 QDC597
QDE: QDE022 QDE029
QDK: QDK001 QDK002 QDK006 QDK007 QDK008 QDK009 QDK011 QDK206
QDM: QDM002 QDM019 QDM027 QDM029 QDM039 QDM041 QDM042 QDM054 QDM055 QDM062
     QDM065 QDM066 QDM068 QDM069 QDM070 QDM073 QDM075 QDM076 QDM079 QDM080
     QDM081 QDM083 QDM084 QDM085 QDM086 QDM087 QDM093 QDM094 QDM095 QDM098
     QDM099 QDM103 QDM105 QDM107 QDM108 QDM108-EU2 QDM109 QDM110 QDM113NA2
     QDM120 QDM122 QDM123 QDM124 QDM126 QDM128 QDM131 QDM134 QDM136 QDM140
     QDM141 QDM143 QDM502 QDM505 QDM507 QDM509 QDM510 QDM512 QDM517
     QDM518&519 QDM520 QDM521 QDM522 QDM523 QDM525 QDM527 QDM531 QDM532
     QDM535 QDM536 QDM538 QDM540 QDM547 QDM548 QDM549 QDM551 QDM556 QDM559
     QDM562 QDM563 QDM564 QDM565 QDM566 QDM567 QDM568 QDM569 QDM571 QDM573
     QDM575 QDM578 QDM579
其它: 安骑行
```

> 注意特殊名：`QDM518&519`（含 &）、`安骑行`（中文）、`QDM108-EU2`（含 -）。
> 脚本会自动 URL 编码，直接原样写名字即可。

## 常用目标速查（直接喂给 svn_ops.py 的 target）

| 想干什么 | target 写法 |
|---|---|
| QDM559 报告目录 | `报告` |
| QDM559 报告-版本测试报告 | `报告/版本测试报告` |
| 任意项目报告目录 | `mob/<项目>/03_ProjectTest/02_SoftwareTestingReport` |
| 任意项目用例 | `mob/<项目>/03_ProjectTest/01_SystemTestingUseCase` |
| 列 MOB 有哪些项目 | `ls mob` |
| 体系文件/模板 | `软测/01_OrganizationalLevel/...` |
| COB 项目 | `软测/02_Project Level/02_COB/<项目>/...` |

## 维护说明

这份地图如何更新：

```bat
%SV% ls ""                                  :: 根
%SV% ls mob                                 :: MOB 项目清单
%SV% tree "mob/<新项目>" --depth 3           :: 新项目结构
```

把变化补进本文件 → 用「skill仓库同步」push svn-ops 目录 → 在导航页「内部SVN」卡片
描述如有出入也顺手改（nav.py link update 24f33553-aff6-4aaa-893f-51bd9795f930）。
