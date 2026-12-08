using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace TCS.Data.Migrations
{
    /// <inheritdoc />
    public partial class FinalizeBankingApprovalAndAccountingSchema : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropForeignKey(
                name: "FK_TransactionApprovalRequests_LedgerEntries_LedgerEntryId",
                table: "TransactionApprovalRequests");

            migrationBuilder.AlterColumn<int>(
                name: "LedgerEntryId",
                table: "TransactionApprovalRequests",
                type: "int",
                nullable: true,
                oldClrType: typeof(int),
                oldType: "int");

            migrationBuilder.AddColumn<string>(
                name: "RequestedEntryType",
                table: "TransactionApprovalRequests",
                type: "nvarchar(80)",
                maxLength: 80,
                nullable: false,
                defaultValue: "");

            migrationBuilder.AddForeignKey(
                name: "FK_TransactionApprovalRequests_LedgerEntries_LedgerEntryId",
                table: "TransactionApprovalRequests",
                column: "LedgerEntryId",
                principalTable: "LedgerEntries",
                principalColumn: "Id",
                onDelete: ReferentialAction.SetNull);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropForeignKey(
                name: "FK_TransactionApprovalRequests_LedgerEntries_LedgerEntryId",
                table: "TransactionApprovalRequests");

            migrationBuilder.DropColumn(
                name: "RequestedEntryType",
                table: "TransactionApprovalRequests");

            migrationBuilder.AlterColumn<int>(
                name: "LedgerEntryId",
                table: "TransactionApprovalRequests",
                type: "int",
                nullable: false,
                defaultValue: 0,
                oldClrType: typeof(int),
                oldType: "int",
                oldNullable: true);

            migrationBuilder.AddForeignKey(
                name: "FK_TransactionApprovalRequests_LedgerEntries_LedgerEntryId",
                table: "TransactionApprovalRequests",
                column: "LedgerEntryId",
                principalTable: "LedgerEntries",
                principalColumn: "Id",
                onDelete: ReferentialAction.Cascade);
        }
    }
}
