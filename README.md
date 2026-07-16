An interactive **Power BI dashboard** that analyzes the activity and health of an open-source GitHub repository using data from the **GitHub REST API**. The project covers the complete Business Intelligence workflow—from data extraction and transformation to data modeling, DAX calculations, visualization, and automated refresh.

---

## Project Overview

This dashboard provides insights into repository performance by tracking:

- Repository activity
- Issue management
- Pull Request lifecycle
- Contributor participation
- Repository health KPIs

The report is designed from the perspective of repository maintainers and project managers to monitor development efficiency and community engagement.

---

## Features

- Executive KPI Dashboard
- Issue Analytics
- Pull Request Analytics
- Contributor Insights
- Interactive slicers and tooltips
- Daily scheduled dataset refresh
- GitHub-style contribution heatmap

---

## Key Metrics

- Total Issues
- Total Pull Requests
- Total Commits
- Total Contributors
- Issue Closure Rate
- Merge Rate
- Average Issue Resolution Time
- Average Pull Request Processing Time

---

## Tech Stack

- **Power BI Desktop**
- **Power Query**
- **DAX**
- **GitHub REST API**
- **Power BI Service** (Scheduled Refresh)

---

## Data Modeling

The report follows a **Star Schema** consisting of:

### Dimension Tables
- DimDates
- DimUsers

### Fact Tables
- Issues
- Pull Requests

A dedicated **Measures** table stores all DAX calculations to keep the model organized.

---

## Dashboard Pages

### Executive Dashboard
Repository KPIs and overall project health.

### Issue Analytics
Issue trends, assignment analysis, closure rate, and resolution time.

### Pull Request Analytics
Pull request trends, merge analysis, processing time, and merge efficiency.

### Contributor Insights
Contributor activity, commit heatmap, hourly and weekday contribution analysis.

---

## Skills Demonstrated

- API Integration
- ETL using Power Query
- Data Cleaning & Transformation
- Data Modeling
- Star Schema Design
- DAX Measures
- Interactive Dashboard Design
- Data Visualization
- Scheduled Cloud Refresh
- Business KPI Development

---

## Repository Structure

```
├── GitHub Repository Analytics.pbix
├── README.md
├── LICENSE
└── Screenshots/
```

---

## Future Improvements

- Support multiple GitHub repositories
- Repository comparison dashboard
- Label and milestone analytics
- Release and deployment tracking
- Advanced contributor productivity metrics

---

## Author

**Anuj C. Kulkarni** as **steam-bell-92**

Built as a portfolio project to demonstrate end-to-end Business Intelligence and Power BI development.
