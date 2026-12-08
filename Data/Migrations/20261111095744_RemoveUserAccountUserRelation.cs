using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace TCS.Data.Migrations
{
    /// <inheritdoc />
    public partial class RemoveUserAccountUserRelation : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropForeignKey(
                name: "FK_AspNetUsers_UserAccounts_UserAccountId",
                table: "AspNetUsers");

            migrationBuilder.DropIndex(
                name: "IX_AspNetUsers_UserAccountId",
                table: "AspNetUsers");

            migrationBuilder.DropColumn(
                name: "UserAccountId",
                table: "AspNetUsers");

            migrationBuilder.AlterColumn<string>(
                name: "OwnerUserId",
                table: "UserAccounts",
                type: "nvarchar(450)",
                nullable: true,
                oldClrType: typeof(string),
                oldType: "nvarchar(max)",
                oldNullable: true);

            migrationBuilder.CreateIndex(
                name: "IX_UserAccounts_OwnerUserId",
                table: "UserAccounts",
                column: "OwnerUserId");

            migrationBuilder.AddForeignKey(
                name: "FK_UserAccounts_AspNetUsers_OwnerUserId",
                table: "UserAccounts",
                column: "OwnerUserId",
                principalTable: "AspNetUsers",
                principalColumn: "Id");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropForeignKey(
                name: "FK_UserAccounts_AspNetUsers_OwnerUserId",
                table: "UserAccounts");

            migrationBuilder.DropIndex(
                name: "IX_UserAccounts_OwnerUserId",
                table: "UserAccounts");

            migrationBuilder.AlterColumn<string>(
                name: "OwnerUserId",
                table: "UserAccounts",
                type: "nvarchar(max)",
                nullable: true,
                oldClrType: typeof(string),
                oldType: "nvarchar(450)",
                oldNullable: true);

            migrationBuilder.AddColumn<int>(
                name: "UserAccountId",
                table: "AspNetUsers",
                type: "int",
                nullable: true);

            migrationBuilder.CreateIndex(
                name: "IX_AspNetUsers_UserAccountId",
                table: "AspNetUsers",
                column: "UserAccountId",
                unique: true,
                filter: "[UserAccountId] IS NOT NULL");

            migrationBuilder.AddForeignKey(
                name: "FK_AspNetUsers_UserAccounts_UserAccountId",
                table: "AspNetUsers",
                column: "UserAccountId",
                principalTable: "UserAccounts",
                principalColumn: "Id",
                onDelete: ReferentialAction.SetNull);
        }
    }
}
