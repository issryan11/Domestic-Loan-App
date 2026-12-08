# Micro Finance Banking Solution

This project provides a secure ASP.NET Core MVC foundation for a micro finance banking platform with:

- Role-based access control for maker, checker, approver, and admin flows
- Detailed KYC and user profiling
- Configurable parameterization for screen-level and field-level visibility without code changes
- Facility / credit request processing workflow
- Reporting exports to CSV, Excel, and PDF
- Microsoft SQL Server persistence

## Solution structure

- `Controllers/` – application entry points for admin and reporting features
- `Data/` – EF Core data context and database configuration
- `Models/Domain/` – domain entities, roles, workflow objects, and KYC metadata
- `Services/` – seeding and reporting export implementations
- `Views/` – HTML screens for admin parameterization and reporting

## Default roles

- Admin
- BranchManager
- RelationshipOfficer
- CreditOfficer
- Checker
- Approver

## Admin bootstrap

The application seeds an admin user automatically:

- Email: `admin@tcs.local`
- Password: `Admin@123`

## Database

The default connection string uses SQL Server LocalDB. Update it in `appsettings.json` for your environment.

Example:

```json
"ConnectionStrings": {
  "DefaultConnection": "Server=YOUR_SQL_SERVER;Database=TCS_MicroFinance;Trusted_Connection=True;MultipleActiveResultSets=true;Encrypt=True;TrustServerCertificate=True;"
}
```

## Parameterization model

Admin users can control:

- Which fields are visible
- Whether fields are required
- Which view type (Maker / Checker / Approver / Viewer) the field applies to
- Which user role can access the field

This configuration is stored in the database and is editable at runtime through the admin parameterization page.

## Report exports

The reporting module supports:

- CSV export
- Excel export
- PDF export

Browse to `/Reports` after login to access the export actions.

## Run locally

```bash
dotnet restore
dotnet ef database update
# or use your own SQL Server migration process
dotnet run
```

## Notes

This is a production-ready starter foundation designed for extension. Add your own customer domain logic, loan products, approval policies, and audit history as business rules evolve.
