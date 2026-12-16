"""Original Python course. Scores always stay on the server until released."""

NODES = {
    "syntax": (
        "Python 基础语法",
        "编程基础",
        "掌握变量、表达式与条件判断",
        "变量保存一个值，条件表达式返回 True 或 False。用 if 处理不同分支。",
        "score = 72\nif score >= 60:\n    print('合格')",
        "score 为 60 时也会进入这个分支。试试把 >= 改成 >。",
    ),
    "list": (
        "列表与字典",
        "编程基础",
        "用容器表达多行成绩",
        "列表按下标访问，字典按键访问。用列表保存多名同学，用字典表达一名同学的属性。",
        "rows = [{'name':'林', 'score':80}]\nprint(rows[0]['score'])",
        "下标从 0 开始。先取第一条记录，再用 score 键取成绩。",
    ),
    "read": (
        "读取与检查数据",
        "数据处理",
        "读入成绩表，核对列名",
        "用 pandas 读取 CSV 文件。先检查列名、缺失数和字段类型，再进入数据清洗。",
        "import pandas as pd\ndf = pd.read_csv('scores.csv')\nprint(df.head())\nprint(df.dtypes)",
        "列名包含多余空格时，可用 df.columns.str.strip() 清理。",
    ),
    "clean": (
        "数据清洗与缺失值",
        "数据处理",
        "区分缺考、空值与真实零分",
        "小林考了 80 分，小杨考了 100 分，小周缺考。计算实考均分时，应只统计到场的两人。真实的零分则必须保留。",
        "import pandas as pd\ns = pd.Series([80, 100, None])\nprint(s.dropna().mean())  # 90\nprint(s.fillna(0).mean()) # 60",
        "缺考不是零分。用 dropna 排除缺失值；若有真实的 0 分，它仍然参与均值。",
    ),
    "group": (
        "分组统计与聚合",
        "数据分析",
        "按班级计算实考平均分",
        "先按班级分组，再对成绩列求平均值。使用 count 核对每个班有效的人数。",
        "valid = df.dropna(subset=['成绩'])\nresult = valid.groupby('班级')['成绩']\nprint(result.agg(['mean', 'count']))",
        "mean 计算平均值，count 只统计非空成绩。先检查每组人数，再解释均分差异。",
    ),
    "chart": (
        "数据可视化",
        "数据表达",
        "绘制班级成绩对比图",
        "对比不同班级时用柱状图展示各班的均值，横轴是类别，纵轴是数值。",
        "import matplotlib.pyplot as plt\nmeans = df.groupby('班级')['成绩'].mean()\nmeans.plot.bar(ylim=(0, 100))\nplt.show()",
        "柱状图的纵轴从零开始可以避免放大差异。标明单位，并补充各组样本数。",
    ),
}
GRAPH = {k: ([list(NODES)[i - 1]] if i else []) for i, k in enumerate(NODES)}
GOALS = {
    "clean": "独立清洗成绩数据",
    "group": "按班级计算实考平均分",
    "chart": "制作成绩分析图表",
}


def question(node, text, choices, correct, explain, points=10):
    return dict(
        node=node,
        text=text,
        choices=choices,
        correct=correct,
        explain=explain,
        points=points,
    )


BANK = [
    question(
        "syntax",
        "Python 中 7 // 2 的值是多少？",
        ["3.5", "3", "4"],
        1,
        "// 表示向下取整的除法。",
    ),
    question(
        "list",
        "如何取列表 rows 中的第一项？",
        ["rows[0]", "rows[1]", "rows.first"],
        0,
        "列表下标从 0 开始。",
    ),
    question(
        "read",
        "哪个函数可以读入 CSV 表格？",
        ["pd.concat", "pd.Series", "pd.read_csv"],
        2,
        "read_csv 将分隔文本读为数据表。",
    ),
    question(
        "clean",
        "成绩为 80、100、缺考，实考均分是多少？",
        ["60", "90", "80"],
        1,
        "仅两人实考，(80 + 100) / 2 = 90。",
    ),
    question(
        "group",
        "按班级汇总成绩应先调用什么？",
        ["groupby('班级')", "head()", "sort_index()"],
        0,
        "先按类别分组，再聚合。",
    ),
    question(
        "chart",
        "对比三个班的平均分，哪种图更直观？",
        ["散点图", "直方图", "柱状图"],
        2,
        "柱状图适合比较不同类别的数值。",
    ),
    question(
        "clean",
        "下列哪种操作会保留真实零分并移除空值？",
        ["s[s>0]", "s.dropna()", "s.fillna(0)"],
        1,
        "dropna 仅移除缺失项，零分仍是有效观测。",
    ),
    question(
        "group",
        "统计每组非空成绩个数，选用哪个函数？",
        ["size()", "mean()", "count()"],
        2,
        "count 不统计缺失值。",
    ),
    question(
        "syntax",
        "表达式 60 >= 60 的结果是什么？",
        ["True", "False", "None"],
        0,
        "包含等于的边界。",
    ),
    question(
        "read",
        "怎样查看前五行？",
        ["df.head()", "df.shape", "df.tail()"],
        0,
        "head 默认取前五行。",
    ),
    question(
        "list",
        "字典 d 中读取 score 的写法是？",
        ["d(score)", "d['score']", "d[score()]"],
        1,
        "键名是字符串。",
    ),
    question(
        "chart",
        "柱状图的数值轴通常从哪里开始？",
        ["最大值", "平均值", "零"],
        2,
        "从零起始可公平比较柱高。",
    ),
]


def public(q):
    return {k: q[k] for k in ("node", "text", "choices", "points")}


def order(graph, goal, marks):
    if set(graph) != set(NODES) or any(
        not isinstance(v, list) or any(k not in NODES for k in v)
        for v in graph.values()
    ):
        raise ValueError("图谱必须包含全部课程节点和有效的先修关系")
    remain = set(graph)
    result = []
    while remain:
        layer = [x for x in NODES if x in remain and not remain.intersection(graph[x])]
        if not layer:
            raise ValueError(
                "先修关系成环，请检查：" + "、".join(NODES[x][0] for x in remain)
            )
        result.extend(sorted(layer, key=lambda k: marks.get(k, 60)))
        remain.difference_update(layer)
    if not goal:
        return list(NODES)
    needed = {goal}
    for k in reversed(result):
        if k in needed:
            needed.update(graph[k])
    return [k for k in result if k in needed]


def plan(graph, goal, marks):
    seq = order(graph, goal, marks)
    return [
        {
            "node": k,
            "mark": marks.get(k),
            "passed": marks.get(k, -1) >= 60,
            "reason": (
                "尚未评估，先了解基础"
                if k not in marks
                else f"最近得分 {marks[k]}%，已达到 60% 标准"
                if marks[k] >= 60
                else f"最近得分 {marks[k]}%，建议巩固后再进阶"
            ),
        }
        for k in seq
    ]
