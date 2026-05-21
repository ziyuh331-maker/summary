#!/bin/bash
# 创建Windows完全兼容的压缩包（英文文件名）

echo "======================================"
echo "  创建Windows兼容版本（英文文件名）"
echo "======================================"
echo ""

# 设置路径
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
TEMP_DIR="${SCRIPT_DIR}/temp_windows_package"
OUTPUT_ZIP="${SCRIPT_DIR}/Optimized-Prompts-for-Windows.zip"

# 清理旧的临时目录
if [ -d "$TEMP_DIR" ]; then
    rm -rf "$TEMP_DIR"
fi

# 创建临时目录
mkdir -p "$TEMP_DIR"

echo "📋 正在创建英文文件名副本..."
echo ""

# 复制并重命名文件（中文 -> 英文）
cp "${SCRIPT_DIR}/00-通用默认模版.md" "$TEMP_DIR/00-Default-Template.md"
cp "${SCRIPT_DIR}/01-会议记录.md" "$TEMP_DIR/01-Meeting-Minutes.md"
cp "${SCRIPT_DIR}/02-知识分享会.md" "$TEMP_DIR/02-Knowledge-Sharing.md"
cp "${SCRIPT_DIR}/03-培训课程.md" "$TEMP_DIR/03-Training-Course.md"
cp "${SCRIPT_DIR}/04-采访记录.md" "$TEMP_DIR/04-Interview-Record.md"
cp "${SCRIPT_DIR}/05-用户研究.md" "$TEMP_DIR/05-User-Research.md"
cp "${SCRIPT_DIR}/06-商务谈判.md" "$TEMP_DIR/06-Business-Negotiation.md"
cp "${SCRIPT_DIR}/07-电话沟通记录.md" "$TEMP_DIR/07-Phone-Communication.md"
cp "${SCRIPT_DIR}/08-播客视频纪要.md" "$TEMP_DIR/08-Podcast-Video-Summary.md"
cp "${SCRIPT_DIR}/09-工作汇报.md" "$TEMP_DIR/09-Work-Report.md"
cp "${SCRIPT_DIR}/10-口述文档.md" "$TEMP_DIR/10-Dictation-Document.md"
cp "${SCRIPT_DIR}/11-视频脚本创作.md" "$TEMP_DIR/11-Video-Script-Creation.md"
cp "${SCRIPT_DIR}/12-法律材料.md" "$TEMP_DIR/12-Legal-Materials.md"
cp "${SCRIPT_DIR}/13-医疗记录.md" "$TEMP_DIR/13-Medical-Records.md"
cp "${SCRIPT_DIR}/14-产品演示.md" "$TEMP_DIR/14-Product-Demo.md"
cp "${SCRIPT_DIR}/15-语音备忘.md" "$TEMP_DIR/15-Voice-Memo.md"
cp "${SCRIPT_DIR}/16-团队建设活动.md" "$TEMP_DIR/16-Team-Building.md"
cp "${SCRIPT_DIR}/17-口述传记历史.md" "$TEMP_DIR/17-Oral-Biography-History.md"
cp "${SCRIPT_DIR}/18-课堂笔记.md" "$TEMP_DIR/18-Class-Notes.md"
cp "${SCRIPT_DIR}/README.md" "$TEMP_DIR/README.md"

# 创建文件名对照表
cat > "$TEMP_DIR/FILE-NAME-REFERENCE.txt" << 'EOF'
====================================
文件名对照表 / File Name Reference
====================================

本压缩包为Windows兼容版本，所有文件名已转为英文以避免乱码。
This is a Windows-compatible package with English filenames to avoid encoding issues.

中文文件名 → 英文文件名
Chinese Filename → English Filename

00-通用默认模版.md → 00-Default-Template.md
01-会议记录.md → 01-Meeting-Minutes.md
02-知识分享会.md → 02-Knowledge-Sharing.md
03-培训课程.md → 03-Training-Course.md
04-采访记录.md → 04-Interview-Record.md
05-用户研究.md → 05-User-Research.md
06-商务谈判.md → 06-Business-Negotiation.md
07-电话沟通记录.md → 07-Phone-Communication.md
08-播客视频纪要.md → 08-Podcast-Video-Summary.md
09-工作汇报.md → 09-Work-Report.md
10-口述文档.md → 10-Dictation-Document.md
11-视频脚本创作.md → 11-Video-Script-Creation.md
12-法律材料.md → 12-Legal-Materials.md
13-医疗记录.md → 13-Medical-Records.md
14-产品演示.md → 14-Product-Demo.md
15-语音备忘.md → 15-Voice-Memo.md
16-团队建设活动.md → 16-Team-Building.md
17-口述传记历史.md → 17-Oral-Biography-History.md
18-课堂笔记.md → 18-Class-Notes.md
README.md → README.md

====================================
使用说明 / Instructions
====================================

所有文件内容完全一致，仅文件名改为英文。
All file contents are identical, only filenames are in English.

如需原始中文文件名版本，请联系文件提供方。
For the original Chinese filename version, please contact the provider.

====================================
EOF

echo "✅ 文件复制完成"
echo ""

# 进入临时目录的父目录进行压缩
cd "$SCRIPT_DIR"

echo "📦 正在创建压缩包..."
echo ""

# 删除旧的压缩包
if [ -f "$OUTPUT_ZIP" ]; then
    rm -f "$OUTPUT_ZIP"
fi

# 创建压缩包
zip -r "Optimized-Prompts-for-Windows.zip" "temp_windows_package" -x "*.DS_Store" "*/.DS_Store" 2>/dev/null

if [ $? -eq 0 ]; then
    echo "✅ 压缩完成！"
    echo ""
    echo "📄 输出文件: Optimized-Prompts-for-Windows.zip"
    echo "📍 文件位置: $OUTPUT_ZIP"
    echo ""
    echo "✨ 特点："
    echo "   ✅ 所有文件名为英文，Windows完全兼容"
    echo "   ✅ 可使用任何解压工具，无乱码问题"
    echo "   ✅ 包含文件名对照表"
    echo ""
else
    echo "❌ 压缩失败"
    exit 1
fi

# 清理临时目录
echo "🧹 清理临时文件..."
rm -rf "$TEMP_DIR"

echo ""
echo "======================================"
echo "  完成！"
echo "======================================"

