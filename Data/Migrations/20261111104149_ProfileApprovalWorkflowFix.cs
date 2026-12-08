using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace TCS.Data.Migrations
{
    /// <inheritdoc />
    public partial class ProfileApprovalWorkflowFix : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropForeignKey(
                name: "FK_ProfileApprovalRequests_AspNetUsers_RequestedByUserId",
                table: "ProfileApprovalRequests");

            migrationBuilder.DropForeignKey(
                name: "FK_ProfileApprovalRequests_AspNetUsers_ReviewedByUserId",
                table: "ProfileApprovalRequests");

            migrationBuilder.DropForeignKey(
                name: "FK_ProfileApprovalRequests_AspNetUsers_TargetUserId",
                table: "ProfileApprovalRequests");

            migrationBuilder.AddForeignKey(
                name: "FK_ProfileApprovalRequests_AspNetUsers_RequestedByUserId",
                table: "ProfileApprovalRequests",
                column: "RequestedByUserId",
                principalTable: "AspNetUsers",
                principalColumn: "Id",
                onDelete: ReferentialAction.Restrict);

            migrationBuilder.AddForeignKey(
                name: "FK_ProfileApprovalRequests_AspNetUsers_ReviewedByUserId",
                table: "ProfileApprovalRequests",
                column: "ReviewedByUserId",
                principalTable: "AspNetUsers",
                principalColumn: "Id",
                onDelete: ReferentialAction.Restrict);

            migrationBuilder.AddForeignKey(
                name: "FK_ProfileApprovalRequests_AspNetUsers_TargetUserId",
                table: "ProfileApprovalRequests",
                column: "TargetUserId",
                principalTable: "AspNetUsers",
                principalColumn: "Id",
                onDelete: ReferentialAction.Restrict);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropForeignKey(
                name: "FK_ProfileApprovalRequests_AspNetUsers_RequestedByUserId",
                table: "ProfileApprovalRequests");

            migrationBuilder.DropForeignKey(
                name: "FK_ProfileApprovalRequests_AspNetUsers_ReviewedByUserId",
                table: "ProfileApprovalRequests");

            migrationBuilder.DropForeignKey(
                name: "FK_ProfileApprovalRequests_AspNetUsers_TargetUserId",
                table: "ProfileApprovalRequests");

            migrationBuilder.AddForeignKey(
                name: "FK_ProfileApprovalRequests_AspNetUsers_RequestedByUserId",
                table: "ProfileApprovalRequests",
                column: "RequestedByUserId",
                principalTable: "AspNetUsers",
                principalColumn: "Id",
                onDelete: ReferentialAction.SetNull);

            migrationBuilder.AddForeignKey(
                name: "FK_ProfileApprovalRequests_AspNetUsers_ReviewedByUserId",
                table: "ProfileApprovalRequests",
                column: "ReviewedByUserId",
                principalTable: "AspNetUsers",
                principalColumn: "Id",
                onDelete: ReferentialAction.SetNull);

            migrationBuilder.AddForeignKey(
                name: "FK_ProfileApprovalRequests_AspNetUsers_TargetUserId",
                table: "ProfileApprovalRequests",
                column: "TargetUserId",
                principalTable: "AspNetUsers",
                principalColumn: "Id",
                onDelete: ReferentialAction.SetNull);
        }
    }
}
