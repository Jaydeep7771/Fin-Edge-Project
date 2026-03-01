const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell,
  Header, Footer, AlignmentType, HeadingLevel, BorderStyle, WidthType,
  ShadingType, PageNumber, PageBreak, LevelFormat, VerticalAlign,
  TabStopType, TabStopPosition, PageNumberElement
} = require('docx');
const fs = require('fs');

// ── Design tokens ─────────────────────────────────────────────
const GOLD   = 'C9A84C';
const NAVY   = '0D1219';
const DARK   = '192130';
const LIGHT  = 'F0F4F8';
const GREY   = '7A8FA8';
const GREEN  = '3DBD78';
const RED    = 'E05252';
const WHITE  = 'FFFFFF';

const border = { style: BorderStyle.SINGLE, size: 1, color: 'D0D8E4' };
const borders = { top: border, bottom: border, left: border, right: border };
const noBorder = { style: BorderStyle.NONE, size: 0, color: 'FFFFFF' };
const noBorders = { top: noBorder, bottom: noBorder, left: noBorder, right: noBorder };

// ── Helper: Heading ───────────────────────────────────────────
function h1(text) {
  return new Paragraph({
    heading: HeadingLevel.HEADING_1,
    spacing: { before: 480, after: 200 },
    border: { bottom: { style: BorderStyle.SINGLE, size: 8, color: GOLD, space: 6 } },
    children: [new TextRun({ text, font: 'Arial', size: 32, bold: true, color: NAVY })]
  });
}

function h2(text) {
  return new Paragraph({
    heading: HeadingLevel.HEADING_2,
    spacing: { before: 360, after: 160 },
    children: [new TextRun({ text, font: 'Arial', size: 26, bold: true, color: NAVY })]
  });
}

function h3(text) {
  return new Paragraph({
    heading: HeadingLevel.HEADING_3,
    spacing: { before: 240, after: 120 },
    children: [new TextRun({ text, font: 'Arial', size: 22, bold: true, color: '253040' })]
  });
}

function body(text, { bold=false, color=NAVY, size=22, spacing={after:160} } = {}) {
  return new Paragraph({
    spacing,
    children: [new TextRun({ text, font: 'Arial', size, bold, color })]
  });
}

function bullet(text, level=0) {
  return new Paragraph({
    numbering: { reference: 'bullets', level },
    spacing: { after: 80 },
    children: [new TextRun({ text, font: 'Arial', size: 21, color: NAVY })]
  });
}

function numbered(text, level=0) {
  return new Paragraph({
    numbering: { reference: 'numbered', level },
    spacing: { after: 80 },
    children: [new TextRun({ text, font: 'Arial', size: 21, color: NAVY })]
  });
}

function space(n=1) {
  return Array.from({length:n}, () => new Paragraph({ spacing: { after: 80 } }));
}

function hr() {
  return new Paragraph({
    spacing: { before: 160, after: 160 },
    border: { bottom: { style: BorderStyle.SINGLE, size: 4, color: 'D0D8E4', space: 1 } },
    children: []
  });
}

function callout(text, icon='ℹ️') {
  return new Paragraph({
    spacing: { before: 160, after: 160 },
    indent: { left: 400, right: 400 },
    shading: { fill: 'EEF4F8', type: ShadingType.CLEAR },
    border: { left: { style: BorderStyle.THICK, size: 12, color: GOLD, space: 4 } },
    children: [
      new TextRun({ text: `${icon}  `, font: 'Arial', size: 21 }),
      new TextRun({ text, font: 'Arial', size: 21, color: '253040' })
    ]
  });
}

function code(text) {
  return new Paragraph({
    spacing: { after: 80 },
    shading: { fill: 'F4F7FA', type: ShadingType.CLEAR },
    children: [new TextRun({ text, font: 'Courier New', size: 18, color: '192130' })]
  });
}

// ── Table helpers ─────────────────────────────────────────────
function makeTable(headers, rows, colWidths) {
  const totalW = colWidths.reduce((a,b)=>a+b,0);
  const hdrRow = new TableRow({
    tableHeader: true,
    children: headers.map((h, i) => new TableCell({
      borders,
      width: { size: colWidths[i], type: WidthType.DXA },
      margins: { top: 80, bottom: 80, left: 120, right: 120 },
      shading: { fill: NAVY, type: ShadingType.CLEAR },
      children: [new Paragraph({
        alignment: AlignmentType.CENTER,
        children: [new TextRun({ text: h, font: 'Arial', size: 18, bold: true, color: WHITE })]
      })]
    }))
  });

  const bodyRows = rows.map((row, ri) => new TableRow({
    children: row.map((cell, ci) => new TableCell({
      borders,
      width: { size: colWidths[ci], type: WidthType.DXA },
      margins: { top: 60, bottom: 60, left: 120, right: 120 },
      shading: { fill: ri % 2 === 0 ? WHITE : 'F8FAFC', type: ShadingType.CLEAR },
      children: [new Paragraph({
        alignment: ci > 0 ? AlignmentType.CENTER : AlignmentType.LEFT,
        children: [new TextRun({ text: String(cell), font: 'Arial', size: 19, color: NAVY })]
      })]
    }))
  }));

  return new Table({
    width: { size: totalW, type: WidthType.DXA },
    columnWidths: colWidths,
    rows: [hdrRow, ...bodyRows]
  });
}

// ── Page Break ─────────────────────────────────────────────────
function pgBreak() {
  return new Paragraph({
    children: [new TextRun({ break: 1 })]
  });
}

// ═══════════════════════════════════════════════════════════════
// DOCUMENT ASSEMBLY
// ═══════════════════════════════════════════════════════════════

const doc = new Document({
  numbering: {
    config: [
      { reference: 'bullets',
        levels: [{ level:0, format:LevelFormat.BULLET, text:'•', alignment:AlignmentType.LEFT,
          style:{ paragraph:{ indent:{ left:520, hanging:260 } } } },
          { level:1, format:LevelFormat.BULLET, text:'◦', alignment:AlignmentType.LEFT,
          style:{ paragraph:{ indent:{ left:880, hanging:260 } } } }]
      },
      { reference: 'numbered',
        levels: [{ level:0, format:LevelFormat.DECIMAL, text:'%1.', alignment:AlignmentType.LEFT,
          style:{ paragraph:{ indent:{ left:520, hanging:280 } } } }]
      },
    ]
  },

  styles: {
    default: { document: { run: { font: 'Arial', size: 22, color: NAVY } } },
    paragraphStyles: [
      { id: 'Heading1', name:'Heading 1', basedOn:'Normal', next:'Normal', quickFormat:true,
        run:{ size:32, bold:true, font:'Arial', color:NAVY },
        paragraph:{ spacing:{ before:480, after:200 }, outlineLevel:0 } },
      { id: 'Heading2', name:'Heading 2', basedOn:'Normal', next:'Normal', quickFormat:true,
        run:{ size:26, bold:true, font:'Arial', color:NAVY },
        paragraph:{ spacing:{ before:360, after:160 }, outlineLevel:1 } },
      { id: 'Heading3', name:'Heading 3', basedOn:'Normal', next:'Normal', quickFormat:true,
        run:{ size:22, bold:true, font:'Arial', color:'253040' },
        paragraph:{ spacing:{ before:240, after:120 }, outlineLevel:2 } },
    ]
  },

  sections: [{
    properties: {
      page: {
        size: { width: 12240, height: 15840 },
        margin: { top: 1260, right: 1260, bottom: 1260, left: 1440 }
      }
    },
    headers: {
      default: new Header({
        children: [
          new Paragraph({
            border: { bottom: { style:BorderStyle.SINGLE, size:4, color:GOLD, space:6 } },
            children: [
              new TextRun({ text: 'FinEdge  –  Risk-Based Investment Recommendation Engine', font:'Arial', size:18, bold:true, color:GOLD }),
              new TextRun({ text: '          User Manual  v1.0', font:'Arial', size:18, color:GREY })
            ]
          })
        ]
      })
    },
    footers: {
      default: new Footer({
        children: [
          new Paragraph({
            border: { top: { style:BorderStyle.SINGLE, size:4, color:'D0D8E4', space:6 } },
            tabStops: [{ type:TabStopType.RIGHT, position:9360 }],
            children: [
              new TextRun({ text:'For educational purposes only. Not financial advice.', font:'Arial', size:16, color:GREY }),
              new TextRun({ text:'\tPage ', font:'Arial', size:16, color:GREY }),
              new TextRun({ children:[new PageNumberElement()], font:'Arial', size:16, color:GREY }),
            ]
          })
        ]
      })
    },
    children: [

      // ══════════════════════════════════════════════════════════
      // COVER PAGE
      // ══════════════════════════════════════════════════════════
      ...space(4),
      new Paragraph({
        alignment: AlignmentType.CENTER,
        spacing: { after: 200 },
        children: [new TextRun({ text: '◆  FinEdge', font:'Arial', size:72, bold:true, color:GOLD })]
      }),
      new Paragraph({
        alignment: AlignmentType.CENTER,
        spacing: { after: 160 },
        children: [new TextRun({ text: 'Risk-Based Investment Recommendation Engine', font:'Arial', size:36, color:NAVY })]
      }),
      new Paragraph({
        alignment: AlignmentType.CENTER,
        spacing: { after: 600 },
        children: [new TextRun({ text: 'User Manual  ·  Version 1.0', font:'Arial', size:24, color:GREY })]
      }),
      ...space(2),
      new Paragraph({
        alignment: AlignmentType.CENTER,
        border: { top:{ style:BorderStyle.SINGLE, size:4, color:GOLD, space:8 }, bottom:{ style:BorderStyle.SINGLE, size:4, color:GOLD, space:8 } },
        spacing: { before:160, after:160 },
        children: [new TextRun({ text: 'NIFTY-50 Historical Data  ·  Modern Portfolio Theory  ·  Monte Carlo Simulation', font:'Arial', size:20, color:GREY })]
      }),
      ...space(8),
      new Paragraph({
        alignment: AlignmentType.CENTER,
        children: [new TextRun({ text: 'Quantitative Finance · Python · Flask · SLSQP Optimisation', font:'Arial', size:20, color:GREY })]
      }),

      pgBreak(),

      // ══════════════════════════════════════════════════════════
      // TABLE OF CONTENTS (manual)
      // ══════════════════════════════════════════════════════════
      h1('Table of Contents'),
      ...['1.  Introduction ..............................................................................  3',
          '2.  System Architecture ......................................................................  4',
          '3.  Installation & Setup .....................................................................  5',
          '4.  Running the Engine (CLI) .................................................................  6',
          '5.  Web Dashboard User Guide .................................................................  7',
          '6.  Financial Concepts Explained ............................................................  11',
          '7.  Understanding the Results ................................................................ 14',
          '8.  Configuration Reference .................................................................  16',
          '9.  Troubleshooting ..........................................................................  17',
          '10. Glossary of Terms .......................................................................  18',
          '11. Disclaimer ..............................................................................  20',
         ].map(line => new Paragraph({
           spacing: { after: 120 },
           children: [new TextRun({ text: line, font: 'Courier New', size: 20, color: '253040' })]
         })),

      pgBreak(),

      // ══════════════════════════════════════════════════════════
      // CHAPTER 1 – INTRODUCTION
      // ══════════════════════════════════════════════════════════
      h1('1.  Introduction'),

      body('FinEdge is a production-grade, quantitative investment recommendation system built on Modern Portfolio Theory (MPT). It ingests 21 years of NIFTY-50 historical OHLC data (2000–2021) and delivers personalised portfolio recommendations matched to three distinct risk profiles: Conservative, Balanced, and Aggressive.'),
      ...space(1),

      h2('1.1  What FinEdge Does'),
      bullet('Cleans and preprocesses raw stock data from individual CSV files'),
      bullet('Calculates key financial metrics: annualised return, volatility, and Sharpe Ratio'),
      bullet('Runs a 10,000-portfolio Monte Carlo simulation to map the Efficient Frontier'),
      bullet('Solves for the Minimum Volatility and Maximum Sharpe Ratio portfolios using SLSQP optimisation'),
      bullet('Recommends a personalised portfolio based on your risk appetite'),
      bullet('Backtests portfolio performance on out-of-sample data (2019–2021)'),
      bullet('Provides a full-featured web dashboard for interactive exploration'),
      ...space(1),

      h2('1.2  Who Is This For'),
      body('FinEdge is designed for:'),
      bullet('Students and academics learning quantitative finance'),
      bullet('Data scientists building FinTech portfolio projects'),
      bullet('Developers demonstrating MPT implementation skills'),
      bullet('Finance professionals exploring algorithmic portfolio construction'),
      ...space(1),

      callout('IMPORTANT: FinEdge is an educational tool only. Results are based on historical data and do not constitute financial advice. Past performance does not guarantee future returns.', '⚠️'),

      h2('1.3  Key Features at a Glance'),
      makeTable(
        ['Feature', 'Detail'],
        [
          ['Data coverage', 'NIFTY-50, 2000–2021 (21 years, 5,305 trading days)'],
          ['Stocks analysed', '11 stocks (after data quality filtering)'],
          ['Monte Carlo portfolios', '10,000 random weight combinations'],
          ['Optimisation algorithm', 'SLSQP (scipy.optimize.minimize)'],
          ['Risk-free rate', '6% per annum (approximates Indian T-bill)'],
          ['Trading days/year', '252 (NSE calendar standard)'],
          ['Backtest period', '2019–2021 (out-of-sample)'],
          ['Web UI', 'Flask dashboard with interactive Canvas charts'],
        ],
        [3200, 6160]
      ),

      pgBreak(),

      // ══════════════════════════════════════════════════════════
      // CHAPTER 2 – SYSTEM ARCHITECTURE
      // ══════════════════════════════════════════════════════════
      h1('2.  System Architecture'),

      h2('2.1  Module Overview'),
      body('The codebase is organized into six focused modules plus a Flask web application:'),
      ...space(1),

      makeTable(
        ['Module', 'File', 'Responsibility'],
        [
          ['Data Cleaning',    'data_cleaning.py', 'Load CSV files, preprocess, compute log-returns, create pivot table'],
          ['Financial Metrics','metrics.py',        'Annualised return, volatility, Sharpe Ratio per stock and portfolio'],
          ['Optimizer',        'optimizer.py',      'Monte Carlo simulation, Max Sharpe & Min Volatility via SLSQP'],
          ['Recommender',      'recommender.py',    'Map risk profiles to portfolios; generate capital allocation'],
          ['Backtest',         'backtest.py',        'NAV simulation, CAGR, Max Drawdown vs equal-weight benchmark'],
          ['Orchestrator',     'main.py',            'CLI entry point; runs full pipeline end-to-end'],
          ['Web App',          'app/app.py',         'Flask server; serves dashboard; exposes REST API endpoints'],
        ],
        [1800, 2000, 5560]
      ),
      ...space(1),

      h2('2.2  Data Flow'),
      numbered('Raw CSV files (one per stock) → data_cleaning.py'),
      numbered('Long-format DataFrame → log-return computation → wide pivot table'),
      numbered('Train/test split: 2000–2018 (train), 2019–2021 (test)'),
      numbered('Training returns → Monte Carlo simulation (10,000 portfolios)'),
      numbered('SLSQP optimisation → Min Volatility & Max Sharpe portfolios'),
      numbered('Risk profile selection → Capital allocation recommendation'),
      numbered('Test returns → Backtest NAV computation → Performance metrics'),
      numbered('All results serialized to data.json → Flask app serves to browser'),
      ...space(1),

      h2('2.3  Technology Stack'),
      makeTable(
        ['Library', 'Version', 'Purpose'],
        [
          ['Python',   '3.10+',  'Core programming language'],
          ['pandas',   '≥ 2.0',   'Data loading, cleaning, pivoting'],
          ['numpy',    '≥ 1.24',  'Numerical arrays, matrix operations'],
          ['scipy',    '≥ 1.10',  'SLSQP portfolio optimisation'],
          ['matplotlib','≥ 3.7',  'Static chart generation (CLI mode)'],
          ['Flask',    '≥ 3.0',   'Web server & REST API'],
          ['Canvas 2D','Browser', 'Interactive dashboard charts (vanilla JS)'],
        ],
        [2000, 1400, 6000]
      ),

      pgBreak(),

      // ══════════════════════════════════════════════════════════
      // CHAPTER 3 – INSTALLATION
      // ══════════════════════════════════════════════════════════
      h1('3.  Installation & Setup'),

      h2('3.1  Prerequisites'),
      bullet('Python 3.10 or newer'),
      bullet('pip (Python package manager)'),
      bullet('Git (optional, for cloning)'),
      bullet('Modern web browser (Chrome, Firefox, Safari, Edge)'),
      ...space(1),

      h2('3.2  Step-by-Step Installation'),

      h3('Step 1 – Clone the repository'),
      code('git clone https://github.com/your-username/finedge.git'),
      code('cd finedge'),
      ...space(1),

      h3('Step 2 – Create a virtual environment (recommended)'),
      code('python -m venv venv'),
      code('source venv/bin/activate          # Windows: venv\\Scripts\\activate'),
      ...space(1),

      h3('Step 3 – Install Python dependencies'),
      code('pip install -r requirements.txt'),
      ...space(1),

      h3('Step 4 – Prepare the dataset'),
      body('Download the NIFTY-50 Stock Market Data (2000–2021) from Kaggle and place all CSV files in a folder called dataset/ at the project root. Each CSV file should represent one stock ticker (e.g., HDFCBANK.csv, ASIANPAINT.csv).'),
      ...space(1),

      callout('The dataset/ folder should be a sibling of the FinEdge/ source folder. The expected directory structure is shown in Section 2.1.', '📁'),
      ...space(1),

      h3('Step 5 – Generate the pre-computed data'),
      code('cd FinEdge'),
      code('python main.py --data-dir ../dataset --capital 500000'),
      body('This runs the full pipeline and saves charts to output/. The web app reads from app/data.json which is generated automatically.'),

      pgBreak(),

      // ══════════════════════════════════════════════════════════
      // CHAPTER 4 – CLI
      // ══════════════════════════════════════════════════════════
      h1('4.  Running the Engine (Command Line)'),

      h2('4.1  Basic Usage'),
      code('python main.py'),
      body('With default settings: reads from ../dataset, uses ₹5,00,000 capital, runs 10,000 Monte Carlo simulations, saves plots to output/.'),
      ...space(1),

      h2('4.2  Full Options'),
      code('python main.py --data-dir /path/to/csvs --capital 1000000 --simulations 10000 --output-dir results'),
      ...space(1),

      makeTable(
        ['Argument', 'Default', 'Description'],
        [
          ['--data-dir',    '../dataset', 'Path to directory containing stock CSV files'],
          ['--capital',     '500000',     'Total investment capital in INR'],
          ['--simulations', '10000',      'Number of Monte Carlo portfolio simulations'],
          ['--output-dir',  'output',     'Directory for saving generated plots'],
        ],
        [2200, 1800, 5360]
      ),
      ...space(1),

      h2('4.3  Pipeline Output'),
      body('After a successful run, the CLI prints:'),
      bullet('Per-stock metrics table (Annualised Return, Volatility, Sharpe)'),
      bullet('Low / Medium / High risk portfolio recommendations with stock weights'),
      bullet('Capital allocation in INR for each recommended portfolio'),
      bullet('Backtest comparison table vs equal-weight benchmark'),
      body('And saves the following plots to the output directory:'),
      bullet('efficient_frontier.png  – Monte Carlo scatter with optimal portfolios marked'),
      bullet('risk_return_scatter.png – Individual stocks in risk/return space'),
      bullet('allocation_low_risk.png, allocation_medium_risk.png, allocation_high_risk.png'),
      bullet('backtest_low_risk.png, backtest_medium_risk.png, backtest_high_risk.png'),
      bullet('summary_panel.png – 2x2 overview panel'),

      pgBreak(),

      // ══════════════════════════════════════════════════════════
      // CHAPTER 5 – WEB DASHBOARD
      // ══════════════════════════════════════════════════════════
      h1('5.  Web Dashboard User Guide'),

      h2('5.1  Starting the Dashboard'),
      code('cd FinEdge/app'),
      code('python app.py'),
      body('Open your browser and navigate to: http://localhost:5000'),
      ...space(1),

      callout('The web dashboard reads from app/data.json. Ensure you have run main.py at least once before starting the web server.', 'ℹ️'),
      ...space(1),

      h2('5.2  Navigation'),
      body('The dashboard has five sections accessible from the top navigation bar:'),
      ...space(1),

      makeTable(
        ['Section', 'Purpose'],
        [
          ['Overview',          'High-level KPIs, portfolio comparison table, and efficient frontier preview'],
          ['Stock Metrics',     'Per-stock annualised return, volatility, Sharpe; interactive scatter and bar charts'],
          ['Efficient Frontier','Full Monte Carlo scatter plot; hover to inspect portfolios; optimal markers'],
          ['Recommender',       'Interactive risk profiler: select Conservative / Balanced / Aggressive, enter capital, get allocation'],
          ['Backtest',          'Out-of-sample NAV curves and performance metrics vs equal-weight benchmark'],
        ],
        [2400, 6960]
      ),
      ...space(1),

      h2('5.3  Overview Section'),
      body('The Overview page provides an executive summary:'),
      bullet('Four KPI cards showing Max Sharpe Ratio, Min Volatility, Best Return, and number of stocks analysed'),
      bullet('A comparison table of the three optimal portfolios (expected return, volatility, Sharpe)'),
      bullet('A compact Efficient Frontier preview chart with colour-coded Sharpe ratios'),
      bullet('Three portfolio cards with quick stats and top holdings – click any card to open the Recommender'),
      ...space(1),

      h2('5.4  Stock Metrics Section'),
      body('Detailed per-stock analysis:'),
      bullet('Sortable metrics table: Annualised Return, Annualised Volatility, Sharpe Ratio'),
      bullet('Risk vs Return scatter – each dot is a stock; colour encodes Sharpe Ratio (green = high SR, red = low SR)'),
      bullet('Sharpe Ratio bar chart – ranked from highest to lowest'),
      bullet('Annualised Return bar chart – green bars = positive, red = negative'),
      ...space(1),

      h2('5.5  Efficient Frontier Section'),
      body('Full Monte Carlo visualisation:'),
      bullet('2,000 sampled portfolios from the 10,000 simulation shown as colour-coded dots'),
      bullet('Colour ramp: dark red (low Sharpe) → gold (high Sharpe) → green (highest Sharpe)'),
      bullet('Blue triangle marks the Minimum Volatility portfolio'),
      bullet('Gold star marks the Maximum Sharpe Ratio portfolio'),
      bullet('Gold diamond marks the Balanced (Medium Risk) portfolio'),
      bullet('The Capital Market Line (CML) is drawn from the risk-free rate through the Max Sharpe portfolio'),
      bullet('Three portfolio cards below show full metrics and top holdings'),
      ...space(1),

      h2('5.6  Recommender Section'),
      body('Interactive portfolio recommendation tool:'),
      ...space(1),

      h3('Step 1 – Select Risk Profile'),
      bullet('Conservative (🛡️): Minimum Volatility portfolio – prioritises capital preservation'),
      bullet('Balanced (⚖️): Efficient Frontier balanced portfolio – moderate risk/return'),
      bullet('Aggressive (🚀): Maximum Sharpe Ratio portfolio – return maximisation'),
      ...space(1),

      h3('Step 2 – Enter Investment Capital'),
      body('Type your investment amount in Indian Rupees into the capital input field. The minimum is ₹10,000. Press Recalculate or Tab to update.'),
      ...space(1),

      h3('Step 3 – Read the Recommendation'),
      body('The system immediately displays:'),
      bullet('KPI cards: Expected Return, Volatility, Sharpe Ratio, Total Capital'),
      bullet('Stock allocation table with weight percentage and INR amount per stock'),
      bullet('Visual allocation bars showing proportional weights'),
      bullet('Donut pie chart with stock legend'),
      ...space(1),

      callout('Example: For ₹5,00,000 Conservative portfolio, DRREDDY receives ₹76,033 (15.2%), BRITANNIA ₹75,902 (15.2%), GAIL ₹68,237 (13.7%), and so on.', '💡'),
      ...space(1),

      h2('5.7  Backtest Section'),
      body('Three tabs (Conservative, Balanced, Aggressive) show the out-of-sample performance from January 2019 to April 2021:'),
      bullet('Six KPI cards per tab: CAGR, Sharpe, Volatility, and Max Drawdown for both the optimised portfolio and the equal-weight benchmark'),
      bullet('NAV line chart: gold line = optimised portfolio, grey dashed = equal-weight benchmark'),
      bullet('Shaded area under the optimised NAV'),
      bullet('Final NAV value labelled at the right edge of each series'),
      ...space(1),

      callout('The 2019–2021 test period includes the COVID-19 market crash of March 2020 – a severe stress event causing drawdowns of 40–90% depending on portfolio concentration. This is an expected worst-case stress test result.', '⚠️'),

      pgBreak(),

      // ══════════════════════════════════════════════════════════
      // CHAPTER 6 – FINANCIAL CONCEPTS
      // ══════════════════════════════════════════════════════════
      h1('6.  Financial Concepts Explained'),

      h2('6.1  Modern Portfolio Theory (MPT)'),
      body('Developed by Harry Markowitz in 1952, MPT demonstrates that it is possible to construct a portfolio with a lower level of risk than any individual asset by exploiting the diversification benefit of combining assets with less-than-perfect correlation.'),
      ...space(1),
      body('The central insight is: risk is not just about holding risky assets, but about how those assets move relative to each other. Two assets each with 30% volatility can be combined into a portfolio with less than 30% volatility if they are not perfectly correlated.'),
      ...space(1),

      h2('6.2  Log Returns vs Simple Returns'),
      body('FinEdge uses daily log returns (continuously compounded returns):'),
      ...space(1),
      code('r_t = ln( Close_t / Close_{t-1} )'),
      ...space(1),
      body('Log returns are preferred over simple returns because:'),
      bullet('Time-additivity: the n-day log return equals the sum of daily log returns'),
      bullet('Symmetry: log returns treat gains and losses symmetrically'),
      bullet('Normal distribution: log returns are more normally distributed, satisfying MPT assumptions'),
      bullet('Numerical stability: avoids compounding rounding errors over long periods'),
      ...space(1),

      h2('6.3  Annualised Metrics'),
      body('All metrics are converted to annual terms assuming 252 trading days per year:'),
      ...space(1),

      makeTable(
        ['Metric', 'Formula', 'Interpretation'],
        [
          ['Annualised Return',     'exp(μ_daily × 252) − 1',    'Expected return per year if the average daily performance repeats'],
          ['Annualised Volatility', 'σ_daily × √252',             'Standard deviation of returns scaled to annual terms'],
          ['Sharpe Ratio',         '(R_annual − 6%) / σ_annual', 'Excess return per unit of total risk; higher is better'],
        ],
        [2400, 3000, 3960]
      ),
      ...space(1),

      h2('6.4  The Efficient Frontier'),
      body('The Efficient Frontier is the set of portfolios that offer the highest expected return for each level of risk. Portfolios below the frontier are sub-optimal – you could get more return for the same risk, or less risk for the same return.'),
      ...space(1),
      body('FinEdge maps the frontier by simulating 10,000 random portfolios, each with a different weight vector drawn from a Dirichlet distribution (ensuring weights are non-negative and sum to 1). The cloud of points reveals the boundary of achievable risk/return combinations.'),
      ...space(1),

      h2('6.5  Optimal Portfolios'),
      body('Two analytically important points on the Efficient Frontier:'),
      ...space(1),

      h3('Minimum Volatility Portfolio'),
      body('The portfolio with the lowest possible standard deviation. Located at the leftmost point of the frontier. Ideal for risk-averse investors whose primary objective is capital preservation. Achieved by solving:'),
      code('minimise  w^T Σ w       subject to: Σw = 1, w ≥ 0'),
      ...space(1),

      h3('Maximum Sharpe Ratio Portfolio'),
      body('The portfolio offering the best risk-adjusted return (excess return per unit of risk). This is the tangency portfolio where the Capital Market Line is tangent to the Efficient Frontier. Achieved by solving:'),
      code('maximise  (w^T μ × 252 − 0.06) / √(w^T Σ w)'),
      code('subject to: Σw = 1, w ≥ 0'),
      ...space(1),

      h2('6.6  Capital Market Line (CML)'),
      body('The CML represents the risk/return trade-off available to investors who can combine the risk-free asset (T-bills, yield ≈ 6%) with the Max Sharpe portfolio. Any point on the CML dominates any portfolio on or below the frontier in terms of Sharpe Ratio.'),
      ...space(1),

      h2('6.7  CAGR and Max Drawdown'),
      body('Two critical backtest metrics:'),
      ...space(1),

      h3('CAGR (Compound Annual Growth Rate)'),
      code('CAGR = (Final NAV / Initial NAV)^(252 / n_trading_days) − 1'),
      body('Represents the year-on-year growth rate if the portfolio grew at a constant pace. More accurate than simple return for multi-year periods.'),
      ...space(1),

      h3('Maximum Drawdown (MDD)'),
      code('MDD = max((Peak NAV − Trough NAV) / Peak NAV)'),
      body('The worst peak-to-trough decline in portfolio value during the backtest period. A critical risk metric: measures the maximum loss an investor would have suffered if they bought at the top and sold at the bottom.'),

      pgBreak(),

      // ══════════════════════════════════════════════════════════
      // CHAPTER 7 – UNDERSTANDING RESULTS
      // ══════════════════════════════════════════════════════════
      h1('7.  Understanding the Results'),

      h2('7.1  Stock Metrics Interpretation'),
      makeTable(
        ['Symbol', 'Ann. Return', 'Ann. Volatility', 'Sharpe', 'Interpretation'],
        [
          ['EICHERMOT',  '20.07%', '66.31%', '0.21', 'Highest return; high concentration risk'],
          ['HDFCBANK',   '10.58%', '49.67%', '0.09', 'Strong return/risk balance'],
          ['HDFC',       '10.54%', '51.96%', '0.09', 'Similar to HDFCBANK'],
          ['ASIANPAINT', '9.41%',  '58.93%', '0.06', 'Solid FMCG compounder'],
          ['DRREDDY',    '6.02%',  '39.82%', '0.00', 'Lowest volatility; pharmaceutical defensiveness'],
          ['CIPLA',      '-2.21%', '51.28%', '-0.16','Negative real return over period'],
        ],
        [1400, 1200, 1800, 1000, 3960]
      ),
      ...space(1),

      h2('7.2  Portfolio Performance Summary'),
      makeTable(
        ['Portfolio', 'Exp. Return', 'Volatility', 'Sharpe', 'Strategy'],
        [
          ['Conservative', '7.49%', '20.98%', '0.07', 'Diversified; 11 stocks; min variance'],
          ['Balanced',     '7.17%', '24.02%', '0.05', 'Moderate concentration; 11 stocks'],
          ['Aggressive',   '30.76%','40.59%', '0.61', 'Concentrated; EICHERMOT-heavy'],
        ],
        [1600, 1400, 1400, 1100, 3860]
      ),
      ...space(1),

      h2('7.3  Backtest Results (2019–2021)'),
      body('The out-of-sample period includes the COVID-19 crash of March 2020. All portfolios and the equal-weight benchmark experienced significant drawdowns:'),
      ...space(1),

      makeTable(
        ['Metric', 'Conservative', 'Balanced', 'Aggressive', 'Equal-Weight'],
        [
          ['CAGR',         '-5.28%',  '-10.22%', '-59.81%', '-3.56%'],
          ['Volatility',   '27.46%',  '30.31%',  '142.81%', '27.34%'],
          ['Sharpe Ratio', '-0.41',   '-0.54',   '-0.46',   '-0.35'],
          ['Max Drawdown', '-42.62%', '-57.51%', '-89.71%', '-43.53%'],
        ],
        [1900, 1700, 1700, 1700, 1700]
      ),
      ...space(1),

      callout('The Aggressive portfolio\'s extreme volatility (142.81%) and drawdown (-89.7%) stem from its 90%+ concentration in Eicher Motors (EICHERMOT), which was severely impacted by the COVID lockdown and sector disruption. This illustrates concentration risk – a critical lesson for practitioners.', '📊'),
      ...space(1),

      h2('7.4  Why MPT Portfolios Under-performed During COVID'),
      body('MPT is based on historical correlations and volatilities. During COVID-19:'),
      bullet('All correlations converged to 1 – diversification benefits collapsed'),
      bullet('Volatility spiked to 2–4× normal levels'),
      bullet('The Max Sharpe portfolio\'s concentration in EICHERMOT proved catastrophic'),
      bullet('The equal-weight benchmark outperformed because it was more diversified'),
      body('This is a well-documented limitation of classical MPT in tail-risk scenarios. Real-world portfolio managers supplement MPT with stress testing, scenario analysis, and drawdown constraints.'),

      pgBreak(),

      // ══════════════════════════════════════════════════════════
      // CHAPTER 8 – CONFIGURATION
      // ══════════════════════════════════════════════════════════
      h1('8.  Configuration Reference'),

      h2('8.1  Financial Constants (metrics.py)'),
      makeTable(
        ['Constant', 'Default', 'Description'],
        [
          ['TRADING_DAYS',   '252',  'Trading days per year (NSE standard)'],
          ['RISK_FREE_RATE', '0.06', 'Annual risk-free rate (6%, approximates Indian T-bill)'],
        ],
        [2400, 1400, 5560]
      ),
      ...space(1),

      h2('8.2  Data Quality Thresholds (data_cleaning.py)'),
      makeTable(
        ['Parameter', 'Value', 'Description'],
        [
          ['Forward-fill limit', '5 days', 'Maximum consecutive NaN days filled by forward-fill'],
          ['Missing data threshold', '20%', 'Stocks with more than 20% missing observations are dropped'],
          ['Minimum Close price', '> 0', 'Rows with zero or negative Close price are removed'],
        ],
        [2200, 1400, 5760]
      ),
      ...space(1),

      h2('8.3  Optimiser Settings (optimizer.py)'),
      makeTable(
        ['Parameter', 'Value', 'Description'],
        [
          ['Algorithm',     'SLSQP',   'Sequential Least-Squares Programming (scipy.optimize)'],
          ['Tolerance',     '1e-12',   'Convergence tolerance for numerical precision'],
          ['Max iterations','1,000',   'Maximum solver iterations before timeout'],
          ['Weight bounds', '[0, 1]',  'No short selling; each weight between 0% and 100%'],
          ['Constraint',    'Σw = 1.0','Weights must sum exactly to 1'],
          ['Simulation seed','42',     'Random seed for reproducibility of Monte Carlo runs'],
        ],
        [2200, 1400, 5760]
      ),
      ...space(1),

      h2('8.4  Train/Test Split'),
      makeTable(
        ['Period', 'Date Range', 'Trading Days', 'Purpose'],
        [
          ['Training', '2000-01-04 → 2018-12-31', '4,728', 'Portfolio optimisation & metric computation'],
          ['Testing',  '2019-01-01 → 2021-04-30', '577',   'Out-of-sample backtest'],
        ],
        [1600, 2400, 1600, 3760]
      ),

      pgBreak(),

      // ══════════════════════════════════════════════════════════
      // CHAPTER 9 – TROUBLESHOOTING
      // ══════════════════════════════════════════════════════════
      h1('9.  Troubleshooting'),

      makeTable(
        ['Problem', 'Likely Cause', 'Solution'],
        [
          ['No CSV files found',        'Wrong data directory path',               'Use --data-dir argument with absolute path'],
          ['"data.json not found"',     'main.py not run before starting app.py',  'Run python main.py first to generate app/data.json'],
          ['Only a few stocks appear',  'Missing or corrupt CSV files',            'Check that CSV files contain valid OHLC data'],
          ['Portfolio weights all equal','Optimiser failed to converge',           'Try reducing --simulations; check for data gaps'],
          ['Charts appear blank',       'Canvas API not supported or ad-blocker',  'Try Chrome or Firefox; disable extensions'],
          ['Port 5000 in use',          'Another process occupies the port',       'Change port in app.py: app.run(port=5001)'],
          ['Slow Monte Carlo',          'Too many simulations on slow hardware',   'Reduce with --simulations 1000'],
        ],
        [2200, 2600, 4560]
      ),

      pgBreak(),

      // ══════════════════════════════════════════════════════════
      // CHAPTER 10 – GLOSSARY
      // ══════════════════════════════════════════════════════════
      h1('10.  Glossary of Terms'),

      makeTable(
        ['Term', 'Definition'],
        [
          ['CAGR',               'Compound Annual Growth Rate – the year-on-year growth assuming constant compounding'],
          ['Capital Market Line','The line from the risk-free asset through the Max Sharpe portfolio'],
          ['Covariance Matrix',  'A symmetric n×n matrix capturing pairwise return co-movements between n stocks'],
          ['Dirichlet Distribution','A distribution over probability vectors; used here to generate random portfolio weights that sum to 1'],
          ['Efficient Frontier', 'The set of portfolios maximising return for each level of risk'],
          ['Log Return',         'ln(Close_t / Close_{t-1}) – the continuously compounded daily return'],
          ['Max Drawdown',       'The worst peak-to-trough decline in portfolio NAV during the backtest'],
          ['Monte Carlo Simulation','Running thousands of random scenarios to approximate a distribution'],
          ['MPT',                'Modern Portfolio Theory – Markowitz (1952) framework for portfolio optimisation'],
          ['NAV',                'Net Asset Value – the current market value of the portfolio, indexed to 1.0 at start'],
          ['NIFTY-50',           'National Stock Exchange of India benchmark index of 50 large-cap stocks'],
          ['OHLC',               'Open-High-Low-Close – standard candlestick price data format'],
          ['Risk-Free Rate',     'The return on a nominally riskless asset; approximated here at 6% (Indian T-bill)'],
          ['Sharpe Ratio',       '(Return − Risk-Free Rate) / Volatility – excess return per unit of total risk'],
          ['SLSQP',              'Sequential Least-Squares Programming – a gradient-based constrained optimisation algorithm'],
          ['Tangency Portfolio', 'The portfolio on the Efficient Frontier where the CML is tangent; equivalent to Max Sharpe'],
          ['Volatility',         'Annualised standard deviation of log returns – the primary measure of risk in MPT'],
        ],
        [2400, 6960]
      ),

      pgBreak(),

      // ══════════════════════════════════════════════════════════
      // CHAPTER 11 – DISCLAIMER
      // ══════════════════════════════════════════════════════════
      h1('11.  Disclaimer'),

      callout(
        'FinEdge is an educational and demonstration project. All portfolio results, recommendations, and analyses are based solely on historical price data and mathematical models. They do not constitute financial advice, investment recommendations, or solicitations to buy or sell any security.',
        '⚠️'
      ),
      ...space(1),
      bullet('Past performance of any portfolio or strategy does not guarantee future results.'),
      bullet('The models used (MPT, Sharpe Ratio, Monte Carlo simulation) rely on assumptions that may not hold in practice, including normally distributed returns and stable correlations.'),
      bullet('The system does not account for transaction costs, taxes, bid-ask spreads, liquidity constraints, or market impact costs.'),
      bullet('The Maximum Sharpe Ratio portfolio is highly sensitive to input estimation errors and may result in concentrated, unstable positions.'),
      bullet('Always consult a qualified financial advisor before making any investment decisions.'),
      bullet('The authors and contributors to FinEdge accept no liability for any financial losses arising from the use of this software.'),
      ...space(2),

      hr(),
      new Paragraph({
        alignment: AlignmentType.CENTER,
        spacing: { before: 240 },
        children: [new TextRun({ text: '◆  FinEdge  –  Where Data Meets Alpha  ◆', font:'Arial', size:22, color:GOLD, bold:true })]
      }),
      new Paragraph({
        alignment: AlignmentType.CENTER,
        spacing: { after: 0 },
        children: [new TextRun({ text: 'Version 1.0  ·  For educational purposes only', font:'Arial', size:18, color:GREY })]
      }),

    ]
  }]
});

Packer.toBuffer(doc).then(buffer => {
  fs.writeFileSync('FinEdge_User_Manual.docx', buffer);
  console.log('User manual generated: FinEdge_User_Manual.docx');
}).catch(err => {
  console.error('Error:', err);
  process.exit(1);
});
