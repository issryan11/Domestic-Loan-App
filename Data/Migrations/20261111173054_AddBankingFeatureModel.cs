using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace TCS.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddBankingFeatureModel : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "PaymentSchedules",
                columns: table => new
                {
                    Id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    FundingReferenceNumber = table.Column<string>(type: "nvarchar(120)", maxLength: 120, nullable: false),
                    CashierUserId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    MerchantUserId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    RepaymentStartDate = table.Column<DateTime>(type: "datetime2", nullable: false),
                    RepaymentEndDate = table.Column<DateTime>(type: "datetime2", nullable: false),
                    ScheduleType = table.Column<int>(type: "int", nullable: false),
                    InstallmentCount = table.Column<int>(type: "int", nullable: false),
                    Notes = table.Column<string>(type: "nvarchar(1000)", maxLength: 1000, nullable: true),
                    IsActive = table.Column<bool>(type: "bit", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "datetime2", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_PaymentSchedules", x => x.Id);
                    table.ForeignKey(
                        name: "FK_PaymentSchedules_AspNetUsers_CashierUserId",
                        column: x => x.CashierUserId,
                        principalTable: "AspNetUsers",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_PaymentSchedules_AspNetUsers_MerchantUserId",
                        column: x => x.MerchantUserId,
                        principalTable: "AspNetUsers",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "FundingDocuments",
                columns: table => new
                {
                    Id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    FundingScheduleId = table.Column<int>(type: "int", nullable: false),
                    FileName = table.Column<string>(type: "nvarchar(250)", maxLength: 250, nullable: false),
                    StoredFileName = table.Column<string>(type: "nvarchar(250)", maxLength: 250, nullable: false),
                    ContentType = table.Column<string>(type: "nvarchar(120)", maxLength: 120, nullable: false),
                    FileSize = table.Column<long>(type: "bigint", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "datetime2", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_FundingDocuments", x => x.Id);
                    table.ForeignKey(
                        name: "FK_FundingDocuments_PaymentSchedules_FundingScheduleId",
                        column: x => x.FundingScheduleId,
                        principalTable: "PaymentSchedules",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_FundingDocuments_FundingScheduleId",
                table: "FundingDocuments",
                column: "FundingScheduleId");

            migrationBuilder.CreateIndex(
                name: "IX_PaymentSchedules_CashierUserId",
                table: "PaymentSchedules",
                column: "CashierUserId");

            migrationBuilder.CreateIndex(
                name: "IX_PaymentSchedules_MerchantUserId",
                table: "PaymentSchedules",
                column: "MerchantUserId");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "FundingDocuments");

            migrationBuilder.DropTable(
                name: "PaymentSchedules");
        }
    }
}
