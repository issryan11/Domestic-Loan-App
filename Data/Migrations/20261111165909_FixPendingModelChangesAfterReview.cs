using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace TCS.Data.Migrations
{
    /// <inheritdoc />
    public partial class FixPendingModelChangesAfterReview : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropForeignKey(
                name: "FK_TransactionApprovalRequests_AspNetUsers_RequestedByUserId",
                table: "TransactionApprovalRequests");

            migrationBuilder.DropForeignKey(
                name: "FK_TransactionApprovalRequests_AspNetUsers_ReviewedByUserId",
                table: "TransactionApprovalRequests");

            migrationBuilder.AddForeignKey(
                name: "FK_TransactionApprovalRequests_AspNetUsers_RequestedByUserId",
                table: "TransactionApprovalRequests",
                column: "RequestedByUserId",
                principalTable: "AspNetUsers",
                principalColumn: "Id",
                onDelete: ReferentialAction.Restrict);

            migrationBuilder.AddForeignKey(
                name: "FK_TransactionApprovalRequests_AspNetUsers_ReviewedByUserId",
                table: "TransactionApprovalRequests",
                column: "ReviewedByUserId",
                principalTable: "AspNetUsers",
                principalColumn: "Id",
                onDelete: ReferentialAction.Restrict);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropForeignKey(
                name: "FK_TransactionApprovalRequests_AspNetUsers_RequestedByUserId",
                table: "TransactionApprovalRequests");

            migrationBuilder.DropForeignKey(
                name: "FK_TransactionApprovalRequests_AspNetUsers_ReviewedByUserId",
                table: "TransactionApprovalRequests");

            migrationBuilder.AddForeignKey(
                name: "FK_TransactionApprovalRequests_AspNetUsers_RequestedByUserId",
                table: "TransactionApprovalRequests",
                column: "RequestedByUserId",
                principalTable: "AspNetUsers",
                principalColumn: "Id",
                onDelete: ReferentialAction.SetNull);

            migrationBuilder.AddForeignKey(
                name: "FK_TransactionApprovalRequests_AspNetUsers_ReviewedByUserId",
                table: "TransactionApprovalRequests",
                column: "ReviewedByUserId",
                principalTable: "AspNetUsers",
                principalColumn: "Id",
                onDelete: ReferentialAction.SetNull);
        }
    }
}
