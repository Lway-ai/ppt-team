function s = matlab_chart_style(ax)
%MATLAB_CHART_STYLE  PPT-TEAM 强制曲线图风格（用户指令 2026-09-26，最高优先级）
%   法典: skills/ppt-conference-style/SKILL.md 第四节。
%   所有生成/重生成的数据曲线图必须经本函数落参，禁止在 regen 脚本里
%   散装手写字体/线宽/色序（builder/judge/consolidator 按此验收）。
%
%   用法:
%     st = matlab_chart_style();                    % 只取样式常量
%     plot(f, y1, 'Color', st.colors(1,:), 'LineWidth', st.line_width);
%     plot(f, y2, 'Color', st.colors(2,:), 'LineWidth', st.line_width);
%     matlab_chart_style(gca);                      % 应用到坐标轴(字体/网格/轴线)
%     xlabel('Frequency (GHz)'); ylabel('S21 (dB)');
%     legend('SP-debug','SP-test','FontWeight','bold');
%
%   序列色序固定 蓝->红->绿; >=4 条序列循环回蓝并追加 marker 区分,
%   曲线一律实线, 图例加粗。

s.colors         = [0 0 1; 1 0 0; 0 1 0];  % #0000FF 蓝 / #FF0000 红 / #00FF00 绿
s.line_width     = 2;                      % 曲线实线 2pt
s.font_name      = 'Arial';
s.font_size      = 16;                     % 轴标/标题/图例/刻度全部 Arial Bold 16
s.font_weight    = 'bold';
s.axes_line_width = 1.5;                   % 坐标轴框线
s.grid           = 'on';
s.legend_weight  = 'bold';

if nargin > 0
    set(ax, 'FontName', s.font_name, 'FontSize', s.font_size, ...
            'FontWeight', s.font_weight, 'LineWidth', s.axes_line_width);
    grid(ax, s.grid);
end
end
