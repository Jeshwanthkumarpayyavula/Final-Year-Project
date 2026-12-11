n=5

size=2*n-1
for i in range(size):
    for j in range(size):  
        if abs(i-(n-1))+abs(j-(n-1))==n-1:
            print("*",end=" ")
        else:    
            print(" ",end=" ")
    print()
    