using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace TCS.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddProfileAndCreditEnhancements : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<string>(
                name: "Address",
                table: "ProfileApprovalRequests",
                type: "nvarchar(max)",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "City",
                table: "ProfileApprovalRequests",
                type: "nvarchar(max)",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "Country",
                table: "ProfileApprovalRequests",
                type: "nvarchar(max)",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "PhoneNumber",
                table: "ProfileApprovalRequests",
                type: "nvarchar(max)",
                nullable: true);

            migrationBuilder.AddColumn<int>(
                name: "UserType",
                table: "ProfileApprovalRequests",
                type: "int",
                nullable: false,
                defaultValue: 0);

            migrationBuilder.AddColumn<string>(
                name: "BusinessAddress",
                table: "CreditFacilityRequests",
                type: "nvarchar(max)",
                nullable: true);

            migrationBuilder.AddColumn<int>(
                name: "CreditType",
                table: "CreditFacilityRequests",
                type: "int",
                nullable: false,
                defaultValue: 0);

            migrationBuilder.AddColumn<string>(
                name: "GuarantorName",
                table: "CreditFacilityRequests",
                type: "nvarchar(max)",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "GuarantorPhone",
                table: "CreditFacilityRequests",
                type: "nvarchar(max)",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "Address",
                table: "AspNetUsers",
                type: "nvarchar(max)",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "City",
                table: "AspNetUsers",
                type: "nvarchar(max)",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "Country",
                table: "AspNetUsers",
                type: "nvarchar(max)",
                nullable: true);

            migrationBuilder.AddColumn<int>(
                name: "UserType",
                table: "AspNetUsers",
                type: "int",
                nullable: false,
                defaultValue: 0);

            migrationBuilder.CreateTable(
                name: "CreditFacilityDocument",
                columns: table => new
                {
                    Id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    CreditFacilityRequestId = table.Column<int>(type: "int", nullable: false),
                    DocumentType = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    FileName = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    StoredFileName = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ContentType = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    FileSize = table.Column<long>(type: "bigint", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "datetime2", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_CreditFacilityDocument", x => x.Id);
                    table.ForeignKey(
                        name: "FK_CreditFacilityDocument_CreditFacilityRequests_CreditFacilityRequestId",
                        column: x => x.CreditFacilityRequestId,
                        principalTable: "CreditFacilityRequests",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_CreditFacilityDocument_CreditFacilityRequestId",
                table: "CreditFacilityDocument",
                column: "CreditFacilityRequestId");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "CreditFacilityDocument");

            migrationBuilder.DropColumn(
                name: "Address",
                table: "ProfileApprovalRequests");

            migrationBuilder.DropColumn(
                name: "City",
                table: "ProfileApprovalRequests");

            migrationBuilder.DropColumn(
                name: "Country",
                table: "ProfileApprovalRequests");

            migrationBuilder.DropColumn(
                name: "PhoneNumber",
                table: "ProfileApprovalRequests");

            migrationBuilder.DropColumn(
                name: "UserType",
                table: "ProfileApprovalRequests");

            migrationBuilder.DropColumn(
                name: "BusinessAddress",
                table: "CreditFacilityRequests");

            migrationBuilder.DropColumn(
                name: "CreditType",
                table: "CreditFacilityRequests");

            migrationBuilder.DropColumn(
                name: "GuarantorName",
                table: "CreditFacilityRequests");

            migrationBuilder.DropColumn(
                name: "GuarantorPhone",
                table: "CreditFacilityRequests");

            migrationBuilder.DropColumn(
                name: "Address",
                table: "AspNetUsers");

            migrationBuilder.DropColumn(
                name: "City",
                table: "AspNetUsers");

            migrationBuilder.DropColumn(
                name: "Country",
                table: "AspNetUsers");

            migrationBuilder.DropColumn(
                name: "UserType",
                table: "AspNetUsers");
        }
    }
}
